"""Persist bounded native phases before advancing; no VM or key material is published."""
from pathlib import Path
import gzip, hashlib, importlib.util, json, os, shutil, subprocess, sys, time, traceback
root=Path(__file__).parent;sys.path.insert(0,str(root));from native import context, REPO
sys.path.insert(0,str(REPO/'lab'));from audio_acceptance import analyze
from fresh_install_acceptance import command
case=root/'desktop';reports=case/'reports';private=case/'private';ram=Path('/dev/shm/server-guardian-parity');ram.mkdir(exist_ok=True,parents=True)
spec=importlib.util.spec_from_file_location('parts','/workspace/work/storage-archives-20261202/arquivo-em-partes.py');parts=importlib.util.module_from_spec(spec);spec.loader.exec_module(parts)
nbd=Path('/workspace/work/ubuntu-desktop-update-20261202/nbd-packages/root');binary=nbd/'usr/bin/nbdkit';plugin=nbd/'usr/lib/x86_64-linux-gnu/nbdkit/plugins/nbdkit-python-plugin.so'

def save(path,value):
    temp=path.with_suffix('.tmp')
    with temp.open('w') as f:json.dump(value,f,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(temp,path)
    fd=os.open(path.parent,os.O_DIRECTORY);os.fsync(fd);os.close(fd)

def reader(script):
    stem=script.name.removesuffix('-reader.py');sock=case/(stem+'.sock');pidfile=case/(stem+'.pid')
    try:
        args=Path('/proc/'+pidfile.read_text().strip()+'/cmdline').read_bytes().split(b'\0')
        if str(script).encode() in args:return
    except OSError:pass
    sock.unlink(missing_ok=True);pidfile.unlink(missing_ok=True)
    with (case/(stem+'.log')).open('ab') as log:
        subprocess.Popen([str(binary),'-r','-f','--unix',str(sock),'--pidfile',str(pidfile),str(plugin),str(script)],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    for _ in range(120):
        if sock.exists():return
        time.sleep(.25)
    raise RuntimeError('Readonly checkpoint reader not ready: '+stem)

def prepare():
    subprocess.run([sys.executable,'/workspace/work/ubuntu-qualification-20261203/bench.py','desktop','prepare'],check=True)
    for script in case.glob('checkpoint-*-reader.py'):reader(script)

def backing(record):
    stem='checkpoint-'+record['sha256'][:12];script=case/(stem+'-reader.py')
    template=Path('/workspace/work/ubuntu-qualification-20261203/server/archive-reader.py').read_text()
    script.write_text(template.replace("folder=root/'ubuntu-server-r1-final-parts'",'folder=Path('+repr(record['archive'])+')'))
    reader(script);return 'nbd+unix:///?socket='+str(case/(stem+'.sock'))

def cold_archive(lab,vm,stage,boot):
    source=Path(vm['image'])
    check=json.loads(subprocess.check_output([lab.config['qemu_img'],'check','--output=json',str(source)],env=lab.environment))
    assert not check.get('check-errors') and not check.get('corruptions')
    with source.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    folder=case/('checkpoint-'+sha[:12]+'-parts')
    record=parts.archive(source,folder,sha,chunk=4*1024**2,reserve_bytes=16*1024**2)
    assert record['status']=='complete' and record['full_reconstruction_sha256']==sha
    evidence={str(p.relative_to(reports)):hashlib.sha256(p.read_bytes()).hexdigest() for p in reports.rglob('*') if p.is_file()}
    checkpoint=dict(status='cold_archived_verified',sha256=sha,archive=str(folder),qemu_check=check,private=True,completed_stage=stage,boot_id=boot,evidence_sha256=evidence,source_deleted_after_reconstruction_verification=True)
    save(case/'checkpoint.json',checkpoint);source.unlink()
    return checkpoint

def playback(lab,vm,stage,boot):
    label={1:'parity_initial',3:'parity_restored',4:'parity_final'}.get(stage)
    audio=private/(vm['name']+'-audio.wav')
    if not label:return
    app=json.loads((reports/(label+'-desktop.json')).read_text());assert app['boot_id']==boot
    result=analyze(audio,{label:app['audio_capture_bytes']});assert result['status']=='passed'
    folder=reports/'audio';folder.mkdir(exist_ok=True);raw=audio.read_bytes();destination=folder/(label+'.wav.gz');destination.write_bytes(gzip.compress(raw,mtime=0))
    save(folder/(label+'.json'),dict(status='passed',boot_id=boot,capture_session=app['audio_capture_session'],file=destination.name,sha256=hashlib.sha256(destination.read_bytes()).hexdigest(),raw_sha256=hashlib.sha256(raw).hexdigest(),ranges={label:app['audio_capture_bytes']},analysis=result))

prepare();record=json.loads((case/'checkpoint.json').read_text());completed=record.get('completed_stage',0)
# A completed stage is accepted only when its disk-backed report bytes still match.
for name,expected in record.get('evidence_sha256',{}).items():assert hashlib.sha256((reports/name).read_bytes()).hexdigest()==expected,name
for stage in range(completed+1,5):
    print('Starting bounded native phase',stage,flush=True)
    lab=context('desktop');vm=lab.config['vms'][0];assert not lab.process(vm)
    source=Path(vm['image']);source.unlink(missing_ok=True)
    subprocess.run([lab.config['qemu_img'],'create','-f','qcow2','-F','qcow2','-b',backing(record),str(source)],env=lab.environment,check=True)
    audio=private/(vm['name']+'-audio.wav');audio.unlink(missing_ok=True);(ram/'desktop-audio.wav').unlink(missing_ok=True);audio.symlink_to(ram/'desktop-audio.wav')
    failure=None;boot=None
    try:
        try:lab.up(vm)
        except RuntimeError as exc:
            if 'SSH readiness timeout' not in str(exc) or not lab.process(vm):raise
            lab.up(vm)
        boot=command(lab,vm,'cat /proc/sys/kernel/random/boot_id').strip()
        subprocess.run([sys.executable,str(root/'checkpoint-stage.py'),str(stage)],check=True)
    except BaseException as exc:
        failure=exc;save(case/('bounded-phase-'+str(stage)+'-failure.json'),dict(error=type(exc).__name__,traceback=traceback.format_exc()))
    finally:lab.down(vm)
    if failure:
        # Preserve the failed disk separately without advancing the successful checkpoint.
        old=case/'checkpoint.json';previous=old.read_bytes()
        if source.exists():cold_archive(lab,vm,stage,boot)
        shutil.copyfile(old,case/('failed-stage-'+str(stage)+'-checkpoint.json'));old.write_bytes(previous)
        raise failure
    playback(lab,vm,stage,boot)
    record=cold_archive(lab,vm,stage,boot)
    audio.unlink(missing_ok=True);(ram/'desktop-audio.wav').unlink(missing_ok=True)
    print('Native phase',stage,'COMMITTED: disk reconstructed and reports/audio saved',flush=True)
captures={name:json.loads((reports/'audio'/(name+'.json')).read_text()) for name in ('parity_initial','parity_restored','parity_final')}
assert all(value['status']=='passed' for value in captures.values())
save(reports/'audio-validation.json',dict(status='passed',method='Independent finalized WAV for each power-cycle phase, tone recomputed from exported synthetic captures',captures=captures))
save(case/'native-desktop-completed.json',dict(status='passed_native_desktop',scope='Cloud GNOME VM; four durably checkpointed power cycles, bounded software checks; no physical-device or Desktop ISO certification'))
print('Ubuntu Desktop completed all four bounded native phases',flush=True)
