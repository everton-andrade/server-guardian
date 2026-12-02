#!/usr/bin/env python3
"""Verify saved Debian GUI acceptance and signatures; does not rerun the VM."""
import argparse,hashlib,json,runpy,sys,wave
from pathlib import Path
EXPECTED='2356a9704096d84d2af56b502809cf905b096c73e6482e45fb3410462d331b8d'

def verify(root,project,source):
 root=root.resolve();index=json.loads((root/'files.json').read_text())
 actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and p!=root/'files.json'}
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
 if profile['source_sha256']!=EXPECTED:raise ValueError('Mixed source packages')
 installed=passed('desktop/installed-source-verification.json')
 if installed['source_sha256']!=EXPECTED or {r['role'] for r in installed['installed_roles']}!={'controller','agent'} or any(r['verified_source_files']!=1317 for r in installed['installed_roles']):raise ValueError('Wrong installed source')
 cli=passed('desktop/native-cli.json')
 if not cli['records'] or any(r['status']!='passed' for r in cli['records']):raise ValueError('CLI check failed')
 for name in ['cli-web-integration','enabled-check','disabled-check','user-services','initial-gui','final-gui','gui-file-persistence','keyboard-fixture-restoration'] :passed('desktop/'+name+'.json')
 passed('native/controller-update.json');passed('native/controller-package-rollback.json')
 if passed('native/controller-runtime-b.json')['active_build_marker']!='B':raise ValueError('Active B runtime was not started')
 if not doc('native/controller-package-rollback.json')['private_state_preserved_exactly']:raise ValueError('Rollback did not preserve private state')
 transition=doc('desktop/disabled-reboot.json')
 if transition['before']==transition['after']:raise ValueError('Feature rollback requires a real reboot')
 result=passed('desktop/qualification/native-result.json')
 counts={'completo':1,'blocos':3,'passo-a-passo':5}
 if {m['mode'] for m in result['modes']}!=set(counts):raise ValueError('Missing execution mode')
 from importlib import import_module
 sys.path[:0]=[str(project),str(project/'tools'),str(project/'sg-module00-controller-agent-v0.1')]
 from control_catalog import Catalog
 from lab.isolation_report import verify_documents
 controls={c.id:c.declaration for c in Catalog().controls}
 boots=doc('desktop/qualification/graphical-reboots.json')
 for b in boots:
  if b['before']==b['after'] or not b['before'] or b['graphical_login']['status'] not in ['passed','already_active']:raise ValueError('Graphical reboot was not proven')
 if len(boots)!=sum(counts.values())+2*len(counts):raise ValueError('Native reboot coverage incomplete')
 for previous,current in zip(boots,boots[1:]):
  if previous['after']!=current['before']:raise ValueError('Discontinuous native boot chain')
 native_security=None;normal_uid=None
 for mode in result['modes']:
  if mode['status']!='passed' or mode['native_before']!=mode['native_after'] or len(mode['apply_reboots'])!=counts[mode['mode']]:raise ValueError('Mode persistence or native restoration incomplete')
  folder=root/'desktop/qualification/modes'/mode['mode']/'persistence'
  records=[json.loads(p.read_text()) for p in folder.glob('*.json')]
  if {r['control']['control_id'] for r in records}!=set(controls) or len(records)!=len(controls):raise ValueError('Wrong control coverage')
  for r in records:
   if r['control']!=controls[r['control']['control_id']] or not r['fixture_removed'] or not r['booted']['result']['persistence']['verified_after_reboot'] or not r['restored']['result']['persistence']['restoration_verified_after_reboot']:raise ValueError('Incomplete control persistence or rollback')
  short=mode['mode'].replace('passo-a-passo','passos')
  for phase in ['unit'+str(counts[mode['mode']])+'_verified','native_restored']:
   functional=doc('desktop/functional/'+short+'_'+phase+'.json')
   if functional['status']!='passed_vm_checks' or functional['uid']<=0 or functional['session']['Active']!='yes' or functional['native_security']['apparmor_service']!='active':raise ValueError('Normal-user Desktop check failed')
   if native_security is None:native_security=functional['native_security'];normal_uid=functional['uid']
   if functional['native_security']!=native_security or functional['uid']!=normal_uid or '-cloud-' in functional['platform']['kernel']:raise ValueError('Native desktop security or identity changed')
   api_phase=doc('desktop/qualification/modes/'+mode['mode']+'/api/'+mode['mode']+'_'+phase+'.json')
   if api_phase['boot_id']!=functional['boot_id']:raise ValueError('API and GUI checks belong to different boots')
   passed('desktop/gui/'+short+'_'+phase+'.json')
 api=[json.loads(p.read_text()) for p in root.rglob('api/*.json') if 'diagnostics' not in p.parts]
 if len(api)<32 or any(a['status']!='passed' or len(a['checks'])!=7 or any(c['status']!='passed' for c in a['checks']) for a in api):raise ValueError('API/SQL coverage incomplete')
 audio=passed('desktop/audio-host-verification.json')
 if len(audio['phases'])!=6 or any(p['status']!='passed' for p in audio['phases']):raise ValueError('Emulated audio output not verified')
 if len({p['boot_id'] for p in audio['phases']})!=6:raise ValueError('Audio checkpoints must belong to six distinct boots')
 tone=runpy.run_path(str(root/'audio-tone-verifier.py'))
 for phase in audio['phases']:
  label=phase['phase'];capture=root/'desktop/audio'/phase['capture'];record=doc('desktop/audio/'+label+'.json')
  if record['boot_id']!=phase['boot_id'] or phase['boot_id'] not in {b['after'] for b in boots}:raise ValueError('Audio boot not qualified')
  if hashlib.sha256(capture.read_bytes()).hexdigest()!=record['capture_sha256']:raise ValueError('Audio capture changed')
  with wave.open(str(capture),'rb') as stream:pcm=stream.readframes(stream.getnframes())
  if hashlib.sha256(pcm).hexdigest()!=record['copied_pcm_sha256']:raise ValueError('PCM samples changed')
  analyze=tone['analyze'];analyze.__globals__['PHASES']=[label]
  if analyze(capture,{label:[tone['data_offset'](capture),capture.stat().st_size]})['status']!='passed':raise ValueError('Known playback tone not verified')

 visual=passed('visual-review.json')
 images={p.relative_to(root).as_posix() for p in (root/'desktop/screenshots').glob('*.png')}
 if any(visual['image_sha256'].get(name)!=index[name] for name in images):raise ValueError('Reviewed screenshot bytes changed')
 if not images or set(visual['reviewed_images'])!=images:raise ValueError('Screenshots not fully reviewed')
 pin=doc('desktop/broker-pin.json');controller=doc('desktop/controller-public.json');agents={}
 for name in ['local-signed-audits','host-signed-audits']:
  identity=doc('desktop/'+name+'.json')['agent_public'];agents[identity['id']]=identity
 documents=[json.loads(p.read_text()) for p in root.rglob('*.json') if p.name!='files.json']
 receipts,responses,signed_boots=verify_documents(documents,{pin['server_id']:(pin,controller)},agents)
 if receipts<105 or responses<30 or len(signed_boots)<12:raise ValueError('Insufficient signed native evidence')
 return dict(status='passed',files=len(index),source_sha256=EXPECTED,modes=3,controls_per_mode=len(controls),hardening_reboots=len(boots),feature_rollback_reboots=1,api_reports=len(api),api_sql_checks=len(api)*7,broker_receipts=receipts,agent_responses=responses,scope='Offline verification of recorded native execution using supplied public pins; not a new VM test or independent identity certification')

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('evidence',type=Path);p.add_argument('--project-root',required=True,type=Path);p.add_argument('--source',required=True,type=Path);a=p.parse_args();print(json.dumps(verify(a.evidence,a.project_root,a.source),indent=2))
