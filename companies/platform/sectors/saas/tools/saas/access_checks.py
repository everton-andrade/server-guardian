"""Fresh pinned Agent session observation; never claims administrative access."""
import json
from uuid import uuid4
from . import remote_adapter


def collect(config):
    from sg00.controller import exchange
    from pathlib import Path
    public=remote_adapter.check_pins(config)
    return exchange(Path(config['ssh_config']),Path(config['known_hosts']),Path(config['controller_state']),public,fresh_connection=True)


class AccessChecks:
    def __init__(self,machines,collector=None):self.machines=machines;self.service=machines.service;self.collector=collector or collect

    def run(self,token,organization,machine):
        with self.service._operation(token,'access_check_authorize') as (db,actor):row=self.machines.row(db,actor,organization,machine,True)
        reply=self.collector(json.loads(row['connection']));self.machines.validate_reply(json.loads(row['connection']),reply)
        identifier=str(uuid4())
        with self.service._operation(token,'access_check_record') as (db,actor):
            self.machines.row(db,actor,organization,machine,True)
            db.execute('INSERT INTO machine_access_checks VALUES (?,?,?,?,?)',(identifier,machine,self.service.auth.clock(),reply['request_id'],remote_adapter.encode(reply)))
            self.service.auth.audit(db,actor.id,organization,'fresh_agent_access_verified',machine)
        return dict(id=identifier,machine_id=machine,status='fresh_agent_session_verified',administrative_session_verified=False,
                    alternate_access_verified=False,authorizes_ssh_change=False,
                    guidance='Conexão nova do Agent com host key e evidência assinada verificadas. Não comprova sudo, console nem sessão administrativa alternativa. Não altere SSH com base apenas nesta consulta.')
