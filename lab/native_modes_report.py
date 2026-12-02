"""Export and verify native CLI mode evidence without private lab state."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
from uuid import UUID
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'tools'), str(ROOT/'sg-module00-controller-agent-v0.1')]
from control_catalog import Catalog
from lab.isolation_report import verify_documents, walk

MODES = {'completo': 1, 'blocos': 3, 'passo-a-passo': 5}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(run, artifact, output):
    context = json.loads((run/'context.json').read_text())
    if context['artifact_sha256'] != sha(artifact):
        raise ValueError('Candidate artifact changed')
    public = Path(context['public'])
    for mode in MODES:
        if json.loads((public/'modes'/mode/'result.json').read_text())['status'] != 'passed':
            raise ValueError('Native mode incomplete')
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(public, output/'evidence')
    private = Path(context['manifest']).parent
    for source, name in [(private/'pin.json','broker-pin.json'), (private/'agent.json','agent-public.json'),
                         (Path('/workspace/work/vm/controller/identity.json'),'controller-public.json')]:
        shutil.copyfile(source, output/name)
    signed = []
    for journal in [private/'operation/journal.sqlite'] + list((private/'mode-acceptance').glob('*/campaign/operation/journal.sqlite')):
        db = sqlite3.connect('file:' + str(journal) + '?mode=ro', uri=True)
        try:
            for row in db.execute('SELECT response FROM observations WHERE response IS NOT NULL'):
                signed.append(json.loads(row[0]))
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'control_steps' in tables:
                for row in db.execute('SELECT detail FROM control_steps'):
                    signed.extend(item for item in walk(json.loads(row[0])) if 'evidence_manifest_hash' in item and 'request_id' in item and 'signature' in item)
        finally:
            db.close()
    (output/'evidence/signed-agent-audits.json').write_text(json.dumps(signed,indent=2)+'\n')
    # The generic harness's descriptive GNOME label is not an assertion of a GUI.
    # This run used the CLI observer, whose native reports explicitly say CLI only.
    for path in (output/'evidence/modes').glob('*/result.json'):
        data=json.loads(path.read_text())
        data['baseline']='Prepared Debian 13 CLI VM; native values and absence of installed control policy checked between modes; historical lab journals retained'
        data['profile']='CLI; GNOME not qualified by this run'
        path.write_text(json.dumps(data,indent=2)+'\n')
    with zipfile.ZipFile(artifact) as z:
        manifest=json.loads(z.read('server-guardian/release-manifest.json'))
    sources={name:digest for name,digest in manifest['files'].items()
             if (name.startswith(('tools/','hardening/','controls/','blocks/','sg-module00-controller-agent-v0.1/'))
                 or ('/' not in name and name.startswith('guardian') and name.endswith('.py'))) and not '/tests/' in name}
    (output/'sources.json').write_text(json.dumps(sources,indent=2)+'\n')
    (output/'scope.json').write_text(json.dumps(dict(platform='Debian 13',profile='native CLI',artifact_sha256=sha(artifact),
        modes=MODES,controls=[c.id for c in Catalog().controls],
        not_qualified=['GNOME/Desktop by this CLI run','multi-VM groups by this single-target run','physical hardware','every subset/permutation','independent CIS certification'],
        metadata_correction='Generic harness descriptive GNOME baseline label replaced by actual CLI profile; signed receipts unchanged',
        trust='Lab signatures and reproducible records; not independent certification'),indent=2)+'\n')
    (output/'files.json').write_text(json.dumps({str(p.relative_to(output)):sha(p) for p in sorted(output.rglob('*')) if p.is_file()},indent=2)+'\n')
    return verify(output)


def verify(root, source=None):
    root=root.resolve();expected=json.loads((root/'files.json').read_text())
    actual={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='files.json'}
    if actual!=set(expected):raise ValueError('Checksum coverage differs')
    for name,digest in expected.items():
        path=root/name
        if path.is_symlink() or not path.resolve().is_relative_to(root) or sha(path)!=digest:
            raise ValueError('Evidence changed or unsafe path: '+name)
    catalog={c.id:c for c in Catalog().controls}
    for mode,count in MODES.items():
        folder=root/'evidence/modes'/mode
        result=json.loads((folder/'result.json').read_text())
        if result['status']!='passed' or set(result['controls'])!=set(catalog) or result['units']!=count or result['native_before']!=result['native_after']:
            raise ValueError('Incomplete native mode: '+mode)
        transitions=result['apply_reboots']+[result['recovery_reboot']]
        if len(result['apply_reboots'])<count:raise ValueError('Missing real reboots')
        for transition in transitions:
            UUID(transition['before']);UUID(transition['after'])
            if transition['before']==transition['after']:raise ValueError('Same boot is not a reboot')
        records=[json.loads(p.read_text()) for p in (folder/'persistence').glob('*.json')]
        if len(records)!=len(catalog) or {r['control']['control_id'] for r in records}!=set(catalog):raise ValueError('Control matrix incomplete')
        for record in records:
            control=catalog[record['control']['control_id']]
            for phase in ['before','applied','repeated','booted','rollback','restored','recovery']:
                if record[phase]['control']!=control.declaration:raise ValueError('Receipt describes another declaration')
            a,b,r=record['applied'],record['booted'],record['restored']
            repeated=record['repeated']
            if (a['result']['value_before']==control.desired or a['result']['value_after']!=control.desired
                    or repeated['result']['value_before']!=control.desired or repeated['result']['value_after']!=control.desired
                    or a['request']['request_id']==repeated['request']['request_id']
                    or a['request']['execution_id']!=repeated['request']['execution_id']
                    or record['rollback']['request']['execution_id']!=a['request']['execution_id']
                    or b['result']['persistence']['verified_after_reboot'] is not True
                    or r['result']['phase']!='restored' or r['result']['value_after']!=a['result']['value_before']
                    or r['result']['persistence']['restoration_verified_after_reboot'] is not True
                    or record.get('fixture_removed') is not True
                    or a['result']['platform']['ID']!='debian' or a['result']['platform']['VERSION_ID']!='13'):
                raise ValueError('Real change/repetition/boot/rollback proof incomplete')
        if json.loads((folder/'recovered-campaign.json').read_text())['status']!='recuperado':raise ValueError('Stale completed campaign after rollback')
        api=list((folder/'api').glob('*.json'))
        if len(api)<2*count+4:raise ValueError('Application checkpoints incomplete')
        for path in api:
            report=json.loads(path.read_text());checks=report.get('checks',[])
            if report.get('status')!='passed' or len(checks)!=7 or any(c.get('status')!='passed' for c in checks) or len({c['name'] for c in checks})!=7:
                raise ValueError('HTTP/SQL acceptance incomplete')
    pin=json.loads((root/'broker-pin.json').read_text());agent=json.loads((root/'agent-public.json').read_text());controller=json.loads((root/'controller-public.json').read_text())
    trusted=json.loads((ROOT/'controls/homologation/trusted-lab.json').read_text())['controller']
    if controller!=trusted:raise ValueError('Unexpected privileged lab Controller')
    agents={agent['id']:agent}
    local=root/'evidence/native-local-roles.json'
    if local.exists():
        extra=json.loads(local.read_text())['agent'];agents[extra['id']]=extra
    documents=[json.loads(p.read_text()) for p in root.rglob('*.json') if p.name!='files.json']
    receipts,responses,boots=verify_documents(documents,{pin['server_id']:(pin,controller)},agents)
    if receipts<105 or responses<30 or len(boots)<10:raise ValueError('Insufficient signed native evidence')
    if source:
        for name,digest in json.loads((root/'sources.json').read_text()).items():
            if sha(source/name)!=digest:raise ValueError('Runtime source changed: '+name)
    return dict(status='passed',profile='Debian 13 native CLI',modes=3,control_mode_pairs=15,
                broker_receipts=receipts,agent_responses=responses,broker_boot_ids=len(boots),
                mode_api_reports=sum(len(list((root/'evidence/modes'/mode/'api').glob('*.json'))) for mode in MODES))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['export','verify']);parser.add_argument('directory',type=Path)
    parser.add_argument('--artifact',type=Path);parser.add_argument('--output',type=Path);parser.add_argument('--check-source',type=Path);args=parser.parse_args()
    if args.action=='export':
        if args.artifact is None or args.output is None:parser.error('export requires --artifact and --output')
        result=export(args.directory,args.artifact,args.output)
    else:result=verify(args.directory,args.check_source)
    print(json.dumps(result,indent=2))
