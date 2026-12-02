#!/usr/bin/env python3
"""Offline verification of recorded native CLI execution using existing crypto verifiers."""
import argparse,hashlib,json,sys
from pathlib import Path
EXPECTED='2356a9704096d84d2af56b502809cf905b096c73e6482e45fb3410462d331b8d'

def verify(root,project,source):
 root=root.resolve();index=json.loads((root/'files.json').read_text());actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p!=root/'files.json'}
 if set(index)!=actual:raise ValueError('Incomplete evidence checksum coverage')
 for name,digest in index.items():
  p=root/name
  if Path(name).is_absolute() or '..' in Path(name).parts or p.is_symlink() or not p.resolve().is_relative_to(root):raise ValueError('Unsafe evidence path')
  if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise ValueError('Evidence changed: '+name)
 if hashlib.sha256(source.read_bytes()).hexdigest()!=EXPECTED:raise ValueError('Wrong frozen source package')
 def doc(name):return json.loads((root/name).read_text())
 def passed(name):
  value=doc(name)
  if value['status']!='passed':raise ValueError('Acceptance incomplete: '+name)
  return value
 profile=passed('profile.json')
 if profile['source_sha256']!=EXPECTED or not profile['fresh_official_cloud_overlay']:raise ValueError('Wrong CLI baseline')
 native=root/'native'
 def native_passed(name):return passed('native/'+name+'.json')
 native_passed('completed');native_passed('clean-cli-baseline')
 installed=native_passed('installed-source-verification')
 if installed['source_sha256']!=EXPECTED or not installed['no_graphical_packages'] or {r['role'] for r in installed['installed_roles']}!={'controller','agent'} or any(r['verified_source_files']!=1317 for r in installed['installed_roles']):raise ValueError('Wrong installed source or roles')
 cli=native_passed('native-cli')
 if not cli['records'] or any(r['status']!='passed' for r in cli['records']):raise ValueError('Native CLI check failed')
 modes=native_passed('native-modes-result')['modes'];counts={'completo':1,'blocos':3,'passo-a-passo':5}
 if {m['mode'] for m in modes}!=set(counts) or len(modes)!=3:raise ValueError('Missing execution mode')
 sys.path[:0]=[str(project),str(project/'tools'),str(project/'sg-module00-controller-agent-v0.1')]
 from control_catalog import Catalog
 from lab.isolation_report import verify_documents
 controls={c.id:c.declaration for c in Catalog().controls}
 for mode in modes:
  if mode['status']!='passed' or mode['native_before']!=mode['native_after'] or len(mode['apply_reboots'])!=counts[mode['mode']]:raise ValueError('Mode restoration incomplete')
  if not mode['entrypoint'].startswith('Installed Controller'):raise ValueError('Installed native CLI not executed')
  folder=native/'modes'/mode['mode'];records=[json.loads(p.read_text()) for p in (folder/'persistence').glob('*.json')]
  if {r['control']['control_id'] for r in records}!=set(controls) or len(records)!=5:raise ValueError('Wrong control coverage')
  if json.loads((folder/'application-campaign.json').read_text())['status']!='concluido' or json.loads((folder/'recovered-campaign.json').read_text())['status']!='recuperado':raise ValueError('Wrong campaign final state')
  for r in records:
   if r['control']!=controls[r['control']['control_id']] or not r['fixture_removed'] or not r['booted']['result']['persistence']['verified_after_reboot'] or not r['restored']['result']['persistence']['restoration_verified_after_reboot']:raise ValueError('Incomplete persistence or rollback')
  for boot in mode['apply_reboots']+[mode['recovery_reboot']]:
   if boot['before']==boot['after']:raise ValueError('Real reboot not proven')
 for name in ['controller-update','controller-package-rollback','user-services','enabled-check','disabled-check','disabled-ack-persistence','postgresql-backup-restore','private-state-backup-restore','invalid-update','idempotent-agent','idempotent-controller','limited-broker-transport','limited-broker-transport-postboot']:native_passed(name)
 for role in ['controller','agent']:
  if native_passed(role+'-runtime-b')['active_build_marker']!='B':raise ValueError('Updated runtime not started')
 if not native_passed('controller-package-rollback')['private_state_preserved_exactly']:raise ValueError('Controller state changed')
 if not passed('native/agent-lifecycle/result.json')['rollback_preserved_private_state']:raise ValueError('Agent state changed')
 for role in ['agent','controller']:
  if native_passed('idempotent-'+role)['installer_result']['status']!='already_installed':raise ValueError('Installer was not idempotent')
 for name in ['limited-broker-transport','limited-broker-transport-postboot']:
  d=native_passed(name)
  if not all(d[k] for k in ['forced_ssh_command','arbitrary_remote_command_denied','arbitrary_sudo_denied','private_broker_key_unreadable']):raise ValueError('Restricted broker transport failed')
 bad_update=native_passed('invalid-update')
 if not all(bad_update[k] for k in ['corrupt_source_rejected','current_link_preserved','active_metadata_preserved','no_pending_update','private_state_preserved_exactly']) or bad_update['exit_code']==0:raise ValueError('Invalid update was not rejected safely')
 backup=native_passed('private-state-backup-restore')
 if not backup['hashes_modes_and_owners_preserved'] or backup['sqlite_integrity_checks']<4:raise ValueError('Private application restoration incomplete')
 if not all(native_passed('disabled-check')[k] for k in ['disabled_after_reboot','data_preserved','signed_base_audit_works']):raise ValueError('Feature rollback incomplete')
 if not native_passed('enabled-check')['acknowledgement_preserved'] or not native_passed('disabled-ack-persistence')['acknowledgement_preserved']:raise ValueError('Alert acknowledgement lost')
 security=native_passed('native-security-checks')
 if {r['test'] for r in security['checks']}!={'replay_same_signed_request','invalid_signature','wrong_server_signed','expired_signed'} or any(r['status']!='passed' or r['exit_code']==0 for r in security['checks']):raise ValueError('Native authorization negative tests missing')
 for name in ['postchange-api-failure','precheck-api-failure']:passed('native/faults/'+name+'/result.json')
 boots=doc('native/reboots.json')
 if len(boots)<19 or any(b['before']==b['after'] for b in boots):raise ValueError('Incomplete native boot coverage')
 for previous,current in zip(boots,boots[1:]):
  if previous['after']!=current['before']:raise ValueError('Discontinuous native boot chain')
 disabled=doc('native/disabled-reboot.json')
 if disabled not in boots or disabled['after']!=doc('native/disabled-check.json')['boot_id'] or disabled['after']!=doc('native/limited-broker-transport-postboot.json')['boot_id']:raise ValueError('Feature rollback not bound to its reboot')
 api=[json.loads(p.read_text()) for p in native.rglob('api/*.json')]
 if len(api)<39 or any(a['status']!='passed' or len(a['checks'])!=7 or any(c['status']!='passed' for c in a['checks']) for a in api):raise ValueError('API/PostgreSQL coverage incomplete')
 pin=doc('broker-pin.json');controller=doc('controller-public.json');identities=doc('agent-identities.json');agents={p['id']:p for p in identities}
 documents=[json.loads(p.read_text()) for p in root.rglob('*.json') if p.name!='files.json']
 receipts,responses,signed_boots=verify_documents(documents,{pin['server_id']:(pin,controller)},agents)
 if receipts<75 or responses<30 or len(signed_boots)<12:raise ValueError('Insufficient signed native evidence')
 return dict(status='passed',files=len(index),source_sha256=EXPECTED,modes=3,controls_per_mode=5,native_reboots=len(boots),api_reports=len(api),api_sql_checks=len(api)*7,native_cli_checks=len(cli['records']),broker_receipts_verified=receipts,agent_responses_verified=responses,scope='Offline verification of saved real execution, using supplied public pins and original signature verifiers; not a new VM run or independent identity certification')
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('evidence',type=Path);p.add_argument('--project-root',required=True,type=Path);p.add_argument('--source',required=True,type=Path);a=p.parse_args();print(json.dumps(verify(a.evidence,a.project_root,a.source),indent=2))
