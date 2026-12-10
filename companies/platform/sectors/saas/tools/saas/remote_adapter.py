"""Bridge to existing SSH audit and control workflow; no new authorization engine."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
for part in ('tools','sg-module00-controller-agent-v0.1'):
    path=str(ROOT/part)
    if path not in sys.path:sys.path.append(path)


def encode(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)


def normalize(spec):
    from sg00.identity import read_public
    required={'ssh_config','known_hosts','controller_state','agent_public'}
    if not isinstance(spec,dict) or not required<=spec.keys() or set(spec)-required-{'broker_pin','checks'}:
        raise ValueError('Invalid connection specification')
    result={key:str(Path(spec[key]).expanduser().resolve(strict=True)) for key in required}
    agent=read_public(Path(result['agent_public']),'agent')
    read_public(Path(result['controller_state'])/'identity.json','controller')
    if not (Path(result['controller_state'])/'private.key').is_file():raise ValueError('Missing Controller private key')
    if 'broker_pin' in spec:
        result['broker_pin']=str(Path(spec['broker_pin']).expanduser().resolve(strict=True))
        pin=json.loads(Path(result['broker_pin']).read_text())
        if not isinstance(pin,dict) or not pin.get('server_id'):raise ValueError('Invalid broker pin')
    checks=spec.get('checks',[])
    if not isinstance(checks,list) or len(checks)>16:raise ValueError('Invalid health checks')
    # General existing probes are validated by their original runtime. The config is OS-owner supplied.
    for check in checks:
        if not isinstance(check,dict) or not {'name','type','target'}<=check.keys():raise ValueError('Invalid health check')
        if check['type'] not in ('http_json','http','tls','dns','sqlite'):raise ValueError('Unknown health check')
    result['checks']=checks
    files=[result[k] for k in ('ssh_config','known_hosts','agent_public')]+[str(Path(result['controller_state'])/'identity.json')]
    if 'broker_pin' in result:files.append(result['broker_pin'])
    result['pins']={path:hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in files}
    result['agent_id']=agent['id']
    return result


def check_pins(config):
    from sg00.identity import read_public
    for path,digest in config['pins'].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest:raise ValueError('Connection or pinned identity changed')
    agent=read_public(Path(config['agent_public']),'agent')
    if agent['id']!=config['agent_id']:raise ValueError('Agent identity changed')
    return agent


def collect(config):
    from sg00.controller import exchange
    agent=check_pins(config)
    reply=exchange(Path(config['ssh_config']),Path(config['known_hosts']),Path(config['controller_state']),agent,fleet_inventory=True)
    if reply['status']!='success' or reply['server_id']!=config['agent_id']:raise ValueError('Unexpected Agent result')
    return reply


class WorkflowAdapter:
    def flow(self,directory):
        from operator_flow import Workflow
        return Workflow(directory)

    def plan(self,directory,machines,control):
        from operator_flow import save
        targets=[];hardening={};checks=[]
        for machine in machines:
            config=json.loads(machine['connection']);check_pins(config)
            if 'broker_pin' not in config:raise ValueError('Configure a verified broker pin before hardening')
            name='m_'+machine['id'].replace('-','')
            targets.append(dict(name=name,server_id=machine['agent_id'],**{k:config[k] for k in ('ssh_config','known_hosts','controller_state','agent_public')}))
            hardening[name]=dict(broker_pin=config['broker_pin'])
            checks.extend(config['checks'])
        directory.mkdir(mode=0o700,parents=True,exist_ok=False)
        save(directory/'source-targets.json',dict(schema_version=1,targets=targets))
        save(directory/'source-group.json',dict(name='SaaS '+directory.name,registry=str(directory/'source-targets.json'),hardening=hardening,checks=checks))
        self.flow(directory).initialize(directory/'source-group.json')
        return self.flow(directory).plan(control)

    def action(self,directory,action,approval=None):
        flow=self.flow(directory)
        if action=='apply':return flow.apply(approval)
        if action=='verify':return flow.verify()
        if action=='recover':return flow.recover(True)
        raise ValueError('Unknown operation')
