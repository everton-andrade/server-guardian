"""Verify bounded native parity evidence without booting VMs or trusting success labels alone."""
import argparse
import gzip
import hashlib
import json
import re
from pathlib import Path
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
_bootstrap=argparse.ArgumentParser(add_help=False)
_bootstrap.add_argument('--project-root',type=Path,default=ROOT)
_bootstrap_args,_=_bootstrap.parse_known_args()
ROOT=_bootstrap_args.project_root.resolve()
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'sg-module00-controller-agent-v0.1')]
from release_identity import identity,RUNTIME_DIRECTORIES
from control_broker import verify_receipt
from sg00.identity import verify
from sg00.security import verify_response
from sg00.evidence_chain import check as check_manifest
from server_guardian_core.models import RequestEnvelope,ResponseEnvelope
from server_guardian_core.canonical import canonical_json

PROFILES={'ubuntu2404-server':'server','debian13-cli':'debian-cli','debian13-desktop':'debian-desktop','ubuntu2404-desktop':'desktop'}


def read(path):return json.loads(path.read_text())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def source_identity(source):
    with zipfile.ZipFile(source) as archive:
        manifest=read_zip(archive,'release-manifest.json')
        assert len([n for n in archive.namelist() if n=='server-guardian/release-manifest.json'])==1
        with tempfile.TemporaryDirectory(prefix='sg-parity-source-') as temp:
            root=Path(temp)
            for name,expected in manifest['files'].items():
                assert not Path(name).is_absolute() and '..' not in Path(name).parts
                body=archive.read('server-guardian/'+name)
                assert hashlib.sha256(body).hexdigest()==expected,name
                first=Path(name).parts[0]
                if (first in RUNTIME_DIRECTORIES or (first.startswith('guardian') and name.endswith('.py'))
                        or name in ('release/product.json','release/acceptance-policy.json')):
                    path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(body)
            return identity(root),manifest


def broker_build(source,product):
    with zipfile.ZipFile(source) as z:
        names={n.removeprefix('server-guardian/'):n for n in z.namelist() if not n.endswith('/')}
        script=z.read(names['hardening/install.sh']).decode()
        match=re.search(r'for module in (.*?); do',script)
        assert match,'Unknown broker packaging recipe'
        files={name+'.py':z.read(names['tools/'+name+'.py']) for name in match.group(1).split()}
        for name in ('entry.py','controls_entry.py','migration_entry.py'):
            files[name]=z.read(names['hardening/'+name])
        files['boot.service']=z.read(names['hardening/server-guardian-persistence.service'])
        files['product-identity.json']=(json.dumps(product,ensure_ascii=False,indent=2)+'\n').encode()
        for name,path in names.items():
            first=Path(name).parts
            module=any(name.startswith('sg-module00-controller-agent-v0.1/'+package+'/') and len(first)==3 and name.endswith('.py') for package in ('sg00','server_guardian_core'))
            if module:files[name.removeprefix('sg-module00-controller-agent-v0.1/')]=z.read(path)
            if (name.startswith('controls/SG-') and len(first)==2 and name.endswith('.json')) or name=='modules/__init__.py' or name.startswith('modules/module_08/'):
                if '__pycache__' not in first:files[name]=z.read(path)
        h=hashlib.sha256()
        for name,body in sorted(files.items()):h.update(name.encode()+bytes([0])+body)
        return 'build-'+h.hexdigest()


def read_zip(archive,name):return json.loads(archive.read('server-guardian/'+name))


def agent_signature(document,pin):
    response=ResponseEnvelope.model_validate_json(json.dumps(document),strict=True)
    assert verify(canonical_json(response,omit_signature=True),response.signature,pin)
    result=document['result']
    check_manifest(result['evidence_manifest'],document['evidence_manifest_hash'],result['inventory'],str(response.request_id),str(response.server_id),pin)


def verify_audio_capture(folder,label,record):
    """Recompute the tone from a bounded, exported synthetic capture."""
    from lab.audio_acceptance import analyze
    assert record['status']=='passed' and record['file']==label+'.wav.gz'
    capture=folder/'audio'/record['file'];assert capture.stat().st_size<=8*1024**2
    assert sha(capture)==record['sha256']
    with gzip.open(capture,'rb') as stream:raw=stream.read(16*1024**2+1)
    assert len(raw)<=16*1024**2 and hashlib.sha256(raw).hexdigest()==record['raw_sha256']
    app=read(folder/(label+'-desktop.json'))
    assert record['boot_id']==app['boot_id'] and record['capture_session']==app['audio_capture_session']
    assert record['ranges']=={label:app['audio_capture_bytes']}
    with tempfile.TemporaryDirectory(prefix='sg-synthetic-audio-') as temp:
        path=Path(temp)/'capture.wav';path.write_bytes(raw);observed=analyze(path,record['ranges'])
    assert observed['status']=='passed','Synthetic 1000 Hz tone was not independently detected'
    return observed


def profile(root,name,kind,product,manifest,source_sha,expected_build):
    folder=root/kind/'reports';install=read(folder/'install-completed.json');cycle=read(folder/'cycle-completed.json');auth=read(folder/'authorization.json');diagnosis=read(folder/'diagnosis.json')
    assert install['status']=='passed_native_install_update_rollback' and install['roles']==2
    assert install['broker_version']==product==cycle['runtime']
    assert install['package_sha256']==source_sha
    for role in ('controller','agent'):
        expected=hashlib.sha256(json.dumps([role,manifest],sort_keys=True).encode()).hexdigest()
        assert read(folder/('install-'+role+'.json'))['release']==expected
        assert read(folder/('reinstall-'+role+'.json'))['release']==expected
        assert read(folder/('program-rollback-'+role+'.json'))['state_restored'] is False
    assert read(folder/'identities-preserved.json')['status']=='passed'
    os_id='ubuntu' if name.startswith('ubuntu') else 'debian';version='24.04' if os_id=='ubuntu' else '13'
    assert diagnosis['phase']=='diagnostic_only' and diagnosis['changes_performed'] is False
    assert diagnosis['inventory']['distribution']==os_id and diagnosis['inventory']['version']==version
    assert auth['status']=='passed_native_authorization'
    for key in ('broker_replay_rejected','broker_resigned_nonce_rejected','tampered_signature_rejected','agent_replay_rejected'):assert auth[key] is True,key
    verify_receipt(auth['broker_receipt'],auth['broker_pin'],auth['controller_public'])
    assert auth['broker_receipt']['result']['executor_build']==expected_build
    request=RequestEnvelope.model_validate_json(json.dumps(auth['agent_request']),strict=True)
    assert verify(canonical_json(request,omit_signature=True),request.signature,auth.get('agent_controller_public',auth['controller_public']))
    verify_response(json.dumps(auth['signed_agent_response']).encode(),request,auth['agent_public'])
    receipts=0
    for phase in ('inventory','old-persistent','rollback','restored','apply','final'):
        report=read(folder/('cycle-'+phase+'.json'));assert report['status']=='passed'
        for receipt in report['receipts']:
            result=verify_receipt(receipt,auth['broker_pin'],auth['controller_public']);receipts+=1
            assert result['executor_build']==expected_build
            if phase in ('old-persistent','final'):assert result['persistence']['verified_after_reboot'] is True
            if phase=='restored':assert result['persistence']['restoration_verified_after_reboot'] is True
    if kind=='server':
        from control_migration import verify_migration
        migrations=[read(p) for p in folder.glob('*-migration.json')]
        assert len(migrations)==3
        inventory=read(folder/'cycle-inventory.json')
        owners={r['request']['execution_id'] for r in inventory['receipts']}
        for receipt in migrations:
            result=verify_migration(receipt,auth['broker_pin'])
            assert result['target'] in owners
            assert receipt['plan']['predecessor']['original']==receipt['plan']['backup']
    assert cycle['status']=='passed_native_control_cycle' and cycle['controls']==5
    assert len(set(cycle['boot_ids']))>=4
    from uuid import UUID
    for boot in cycle['boot_ids']:UUID(boot)
    api=[read(p) for p in (folder/'api').glob('parity-*.json')]
    assert len(api)>=4
    for report in api:
        assert report['status']=='passed' and len(report['checks'])==7
        assert all(c['status']=='passed' for c in report['checks'])
    checks=dict(install='install-completed.json',diagnosis='diagnosis.json',apply='cycle-apply.json',
                persistence_after_reboot='cycle-final.json',rollback='cycle-rollback.json',rollback_after_reboot='cycle-restored.json',
                program_update='install-completed.json',program_rollback='program-rollback-controller.json',
                identity_preserved='identities-preserved.json',replay_rejected='authorization.json',signed_evidence='authorization.json',api_postgresql='cycle-completed.json')
    if 'desktop' in name:
        assert read(root/kind/'native-desktop-completed.json')['status']=='passed_native_desktop'
        audio=read(folder/'audio-validation.json');assert audio['status']=='passed'
        assert set(audio['captures'])=={'parity_initial','parity_restored','parity_final'}
        for label,record in audio['captures'].items():verify_audio_capture(folder,label,record)
        for phase in ('parity_initial','parity_restored','parity_final'):
            app=read(folder/(phase+'-desktop.json'));assert app['status']=='passed_vm_checks'
            assert read(folder/(phase+'-keyboard-fixture.json'))['original']==read(folder/(phase+'-keyboard-fixture.json'))['restored']
            if kind=='debian-desktop':
                graphical=read(folder/'gui'/(phase+'.json'));assert graphical['status']=='passed'
                assert graphical['boot_id']==app['boot_id']
            else:
                editor=read(folder/(phase+'-editor.json'));assert editor['status']=='passed'
                assert editor['boot_id']==app['boot_id']
                assert read(folder/(phase+'-browser.json'))['status']=='passed'
        checks.update(login='parity_final-desktop.json',editor_save='gui/parity_final.json' if kind=='debian-desktop' else 'parity_final-editor.json',
                      browser='gui/parity_final.json' if kind=='debian-desktop' else 'parity_final-browser.json',network='parity_final-desktop.json',printing='parity_final-desktop.json',audio_playback='audio-validation.json')
    return dict(schema='sg.acceptance.result.v1',profile=name,native=True,status='passed',runtime_sha256=product['runtime_sha256'],product_version=product['version'],
                os_id=os_id,version_id=version,roles=['controller','agent'],controls=['SG-03-DMESG','SG-03-FIFOS','SG-03-HARDLINKS','SG-03-KPTR','SG-03-SUID-DUMPS'],boot_ids=cycle['boot_ids'],
                checks={key:dict(status='passed',evidence=kind+'/reports/'+file,sha256=sha(folder/file)) for key,file in checks.items()},
                verified_broker_receipts=receipts,api_sql_checks=sum(len(r['checks']) for r in api),source_sha256=source_sha,
                scope='Existing emulated cloud VM; bounded five-control and application lifecycle. Not a clean ISO, physical devices, independent attestation or CIS certification.')


def fleet(root,product):
    folder=root/'fleet';result=read(folder/'result.json');pins=read(folder/'public-identities.json');restored=read(folder/'network-fixture-restored.json')
    assert result['status']=='passed_native_multi_vm_fleet' and result['runtime']==product
    assert len(set(result['machine_ids']))==2
    assert result['replay_rejected'] is True and result['wrong_pin_rejected'] is True
    assert restored['status']=='passed' and restored['exact_firewall_restored'] is True
    agent_signature(result['signed_response'],pins['remote_agent'])
    assert result['signed_response']['server_id']==pins['remote_agent']['id']
    assert all(m['status']=='current' for m in result['local_unaffected']['machines'])
    assert all(m['status']=='current' for m in result['recovered']['machines'])
    assert any(m['status']=='pending' for m in result['offline']['machines'])
    return dict(native=True,status='passed',runtime_sha256=product['runtime_sha256'],machine_ids=result['machine_ids'],
                checks={key:dict(status='passed',evidence='fleet/result.json',sha256=sha(folder/'result.json')) for key in ('separate_machines','agent_identity_pinned','groups_isolated','offline_agent','replay_rejected','signed_collection')},
                scope=result['transport_scope'],firewall_restoration_sha256=sha(folder/'network-fixture-restored.json'))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project-root',type=Path,default=ROOT);p.add_argument('evidence',type=Path);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path);p.add_argument('--allow-pending',action='store_true');args=p.parse_args()
    product,manifest=source_identity(args.source);source_sha=sha(args.source);expected_build=broker_build(args.source,product);reports={};pending={}
    for name,kind in PROFILES.items():
        try:reports[name]=profile(args.evidence,name,kind,product,manifest,source_sha,expected_build)
        except (OSError,ValueError,KeyError,AssertionError,TypeError) as exc:pending[name]=type(exc).__name__+': '+str(exc)
    try:reports['fleet']=fleet(args.evidence,product)
    except (OSError,ValueError,KeyError,AssertionError,TypeError) as exc:pending['fleet']=type(exc).__name__+': '+str(exc)
    document=dict(schema='sg.native-parity.verification.v1',ready=not pending,product=product,source_sha256=source_sha,reports=reports,pending=pending)
    if args.output:args.output.write_text(json.dumps(document,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(ready=not pending,verified=list(reports),pending=pending),ensure_ascii=False,indent=2))
    if pending and not args.allow_pending:p.exit(2)


if __name__=='__main__':main()
