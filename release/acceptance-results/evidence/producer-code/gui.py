"""Owned VM graphical regression; failed input remains a failed check."""
from pathlib import Path
import json,shutil,time,secrets,sys,subprocess
from native import context,REPO,ROOT
sys.path[:0]=[str(REPO/'lab'),str(REPO/'tools'),str(REPO/'sg-module00-controller-agent-v0.1')]
from fresh_install_acceptance import command,send
from desktop_console import Console
from operator_flow import save

def run_gui(kind,label):
 global lab,vm,root,private,public,screens,repo,bench
 lab=context(kind);vm=lab.config['vms'][0];root=ROOT/kind;private=root/'private';public=root/'reports';public.mkdir(exist_ok=True);repo=REPO;bench=Path('/workspace/work/ubuntu-qualification-20261203')
 prior=Path('/workspace/work/ubuntu-desktop-update-20261202');screens=public/'screenshots';screens.mkdir(exist_ok=True)
 for path in (prior/'reports/screenshots').glob('*.png'):
  if not (screens/path.name).exists():shutil.copyfile(path,screens/path.name)
 for name in ['gdm-user-list-reference.png','gdm-password-reference.png']:
  shutil.copyfile(Path('/workspace/work/ubuntu-qualification-20261203/desktop/reports/screenshots')/name,screens/name)
 if not (private/'desktop-user.json').exists():shutil.copyfile(prior/'private/desktop-user.json',private/'desktop-user.json')
 shutil.copyfile(prior/'a11y-r1.py',root/'a11y-r1.py')
 code=(bench/'gui-helpers.py').read_text()
 exec(compile(code,'owned-vm-gui-helpers','exec'),globals())
 exec(compile((prior/'browser-check.py').read_text(),'owned-vm-browser-helper','exec'),globals())
 desktop_login(label)
 # Preserve completed same-boot editor/browser checks when only the application probe was interrupted.
 editor=public/(label+'-editor.json');browser=public/(label+'-browser.json')
 boot=command(lab,vm,'cat /proc/sys/kernel/random/boot_id').strip()
 if editor.exists() and browser.exists():
  old_editor=json.loads(editor.read_text());old_browser=json.loads(browser.read_text())
  if old_editor.get('status')=='passed' and old_editor.get('boot_id')==boot and old_browser.get('status')=='passed':
   desktop_probe(label)
   print(kind,label,'completed same-boot editor/browser retained; native application probe passed',flush=True);return
 uid=command(lab,vm,'id -u sgdesktop').strip();user='sudo -u sgdesktop env XDG_RUNTIME_DIR=/run/user/'+uid+' DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/'+uid+'/bus '
 # loginctl becomes active before GNOME imports its display into user units.
 deadline=time.monotonic()+180;attempts=[]
 while time.monotonic()<deadline:
  result=lab.ssh(vm,user+"sh -c 'systemctl --user show-environment | grep -E \"^WAYLAND_DISPLAY=wayland-[0-9]+$\"'",check=False,timeout=20)
  attempts.append(result.returncode)
  if result.returncode==0:break
  time.sleep(2)
 else:raise RuntimeError('Native user service display not ready; no editor launched')
 save(public/(label+'-session-ready.json'),dict(status='passed',criterion='GNOME imported WAYLAND_DISPLAY into actual user service environment',attempts=attempts,boot_id=command(lab,vm,'cat /proc/sys/kernel/random/boot_id').strip()))
 send(lab,vm,(root/'a11y-r1.py').read_bytes(),'sudo tee /home/sgdesktop/guardian-a11y.py >/dev/null');command(lab,vm,'sudo chown sgdesktop:sgdesktop /home/sgdesktop/guardian-a11y.py')
 attempt=label+'-'+secrets.token_hex(3);path='/home/sgdesktop/parity-editor-'+attempt+'.txt';expected='Guardian 6\n'
 send(lab,vm,b'Baseline written before GUI editing.\n',user+'tee '+path+' >/dev/null')
 command(lab,vm,user+'systemd-run --user --collect --unit guardian-parity-editor-'+attempt+' env GSK_RENDERER=cairo LIBGL_ALWAYS_SOFTWARE=true gnome-text-editor --standalone --new-window '+path,timeout=60)
 with Console(private/(vm['name']+'.qmp')) as con:con.keys('esc');con.keys('alt','tab')
 deadline=time.monotonic()+120
 while time.monotonic()<deadline:
  apps=json.loads(command(lab,vm,user+'python3 /home/sgdesktop/guardian-a11y.py inspect --app text',timeout=90))
  frames=[n for a in apps for n in a['nodes'] if n['role']=='frame' and Path(path).name in n['name']]
  if any(n['active'] for n in frames):break
  time.sleep(2)
 else:raise RuntimeError('Active native editor not proven')
 with Console(private/(vm['name']+'.qmp')) as con:
  con.keys('ctrl','a',delay=.5);con.type_text(expected.rstrip('\n'),delay=.35);con.keys('ctrl','s',delay=.35)
 deadline=time.monotonic()+60
 while time.monotonic()<deadline:
  actual=command(lab,vm,user+'cat '+path)
  if actual==expected:break
  time.sleep(2)
 else:
  save(public/(label+'-editor-failed.json'),dict(status='failed',expected=expected,actual=actual));raise RuntimeError('Editor did not save exact synthetic keyboard input')
 with Console(private/(vm['name']+'.qmp')) as con:con.screenshot(screens/(label+'-editor.png'));con.keys('alt','f4')
 save(public/(label+'-editor.json'),dict(status='passed',normal_user=True,typing_key_delay_seconds=.35,selection_key_delay_seconds=.5,clipboard_used=False,exact_saved_bytes=True,boot_id=command(lab,vm,'cat /proc/sys/kernel/random/boot_id').strip()))
 browser_check(label)
 desktop_probe(label)
 print(kind,label,'native graphical editor, browser and applications passed',flush=True)


def run_debian_gui(kind,label):
 import shlex
 lab=context(kind);vm=lab.config['vms'][0];r=ROOT/kind;private=r/'private';public=r/'reports';public.mkdir(exist_ok=True)
 prior=Path('/workspace/work/debian13-desktop-unified-20261202');templates=r/'desktop-screenshots';templates.mkdir(exist_ok=True)
 for path in (prior/'desktop-screenshots').glob('*.png'):
  if not (templates/path.name).exists():shutil.copyfile(path,templates/path.name)
 original=prior/'cases/native/private/debian13-step2/desktop-user.json'
 if not (private/'desktop-user.json').exists():shutil.copyfile(original,private/'desktop-user.json')
 ctx=dict(lab=lab,vm=vm,private=private,root=r,public=public,command=command,send=send,Console=Console)
 login_source=Path('/workspace/work/debian13-step2-durable/login.py').read_text().replace("ctx=runpy.run_path('/workspace/work/debian13-step2-durable/context.py')",'ctx=provided_context')
 login_scope=dict(provided_context=ctx,__name__='native_lab_login');exec(compile(login_source,'native-debian-login','exec'),login_scope)
 login=login_scope['login'](label);save(public/(label+'-login.json'),login)
 ui_source=Path('/workspace/work/debian13-step2-durable/ui.py').read_text().replace("ctx=runpy.run_path('/workspace/work/debian13-step2-durable/context.py')",'ctx=provided_context').replace("template=runpy.run_path('/workspace/work/debian13-step2-durable/login.py')['template']","template=provided_template").replace("    wait_editor(filename)","    with Console(private/(vm['name']+'.qmp')) as console:console.keys('esc');console.keys('alt','tab')\n    wait_editor(filename)").replace("content='Guardian GUI saved '+label+'\\n'","content='Guardian 6\\n'").replace("console.type_text(content.rstrip('\\n'));console.keys('ctrl','s')","console.type_text(content.rstrip('\\n'),delay=.35);console.keys('ctrl','s')")
 ui_scope=dict(provided_context=ctx,provided_template=login_scope['template'],__name__='native_lab_gui');exec(compile(ui_source,'native-debian-gui','exec'),ui_scope)
 attempt=label+'-'+secrets.token_hex(3)
 result=ui_scope['phase'](attempt);result['logical_phase']=label;result['boot_id']=command(lab,vm,'cat /proc/sys/kernel/random/boot_id').strip();save(public/'gui'/(label+'.json'),result);save(public/(label+'-gui.json'),result)
 # Reuse the application probe, not Ubuntu login templates.
 global root,screens,repo,bench
 globals().update(lab=lab,vm=vm,root=r,private=private,public=public,screens=public/'screenshots',repo=REPO,bench=Path('/workspace/work/ubuntu-qualification-20261203'))
 scope=globals();exec(compile((scope['bench']/'gui-helpers.py').read_text(),'native-application-probe','exec'),scope)
 scope['desktop_login']=lambda name:login_scope['login'](name)
 scope['desktop_probe'](label)
 print(kind,label,'native editor, browser and applications passed',flush=True)


def check(kind,label):
 lab=context(kind);vm=lab.config['vms'][0]
 uid=command(lab,vm,'id -u sgdesktop').strip();user='sudo -u sgdesktop env XDG_RUNTIME_DIR=/run/user/'+uid+' DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/'+uid+'/bus '
 key='org.gnome.desktop.peripherals.keyboard repeat'
 original=command(lab,vm,user+'gsettings get '+key).strip()
 command(lab,vm,user+'gsettings set '+key+' false')
 try:
  if kind=='debian-desktop':run_debian_gui(kind,label)
  else:run_gui(kind,label)
 finally:
  command(lab,vm,user+'gsettings set '+key+' '+original)
  restored=command(lab,vm,user+'gsettings get '+key).strip();assert restored==original
  save(ROOT/kind/'reports'/(label+'-keyboard-fixture.json'),dict(original=original,restored=restored,temporary_virtual_input_repeat=False,scope='Test input fixture only; not a hardening change'))


if __name__=='__main__':check(sys.argv[1],sys.argv[2])
