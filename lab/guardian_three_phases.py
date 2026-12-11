"""Guardian Três Fases: native Lynis and defensive acceptance in a disposable VM."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import http.server
import threading
import subprocess
import tarfile
import tempfile
import time

from fresh_install_acceptance import AptProxy, Lab, send
from guest_reboot import reboot_guest

ROOT = Path(__file__).resolve().parents[1]
BENCH = '/opt/guardian-bench'
SRC = BENCH + '/server-guardian'
PY = 'PYTHONPATH=.:tools:sg-module00-controller-agent-v0.1:/home/tester/libs python3'
PROFILE = ['KRNL-5820', 'AUTH-9286', 'AUTH-9328', 'NETW-3200', 'SSH-7408']
REPORT = ['BANN-7126', 'BANN-7130', 'KRNL-6000']


def run(manifest, out, lynis, wheelhouse, libraries, resume=False, resume_active=False, resume_refined=False, resume_restored=False):
    lab = Lab(manifest)
    vm, = lab.config['vms']
    out.mkdir(parents=True, exist_ok=resume or resume_active or resume_refined or resume_restored)
    def shell(cmd, timeout=600):
        p = lab.ssh(vm, 'set -eu; '+cmd, timeout=timeout, check=False)
        if p.returncode:
            raise RuntimeError((p.stderr or p.stdout)[-1600:])
        return p.stdout
    def save(name, data):
        (out/name).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n')
    def stage(name):
        print(vm['name'], name, flush=True)
    fixture=SRC+'/docs/lab/ensaio-debian13'
    if not (resume or resume_active or resume_refined or resume_restored):
        stage('preparar')
        shell("test \"$(id -un)\" = tester; systemd-detect-virt --vm; test ! -e /opt/guardian-bench; sudo mkdir -m 755 /opt/guardian-bench")
        data = subprocess.check_output(['git','archive','--format=tar.gz','--prefix=server-guardian/','HEAD'],cwd=ROOT)
        send(lab,vm,data,'sudo tar xzf - -C '+BENCH)
        send(lab,vm,lynis.read_bytes(),'sudo tar xzf - --no-same-owner -C '+BENCH)
        version=shell('python3 -c "import sys; print(str(sys.version_info.major)+str(sys.version_info.minor))"').strip()
        buf=io.BytesIO()
        with tarfile.open(fileobj=buf,mode='w:gz') as t:
            for mod in ('_pytest','pytest','packaging','pygments','py.py','pluggy','iniconfig','faker','typing_extensions.py'):
                t.add(libraries/mod,arcname='libs/'+mod,filter=lambda e: None if '__pycache__' in e.name else e)
            for pattern in ('pydantic-*.whl','pydantic_core*cp'+version+'-*.whl','annotated_types*.whl','typing_*.whl'):
                for wh in wheelhouse.glob(pattern):t.add(wh,arcname='wheels/'+wh.name)
        send(lab,vm,buf.getvalue(),'tar xzf -; for w in wheels/*.whl; do python3 -m zipfile -e "$w" libs; done')
        fixture=SRC+'/docs/lab/ensaio-debian13'
        shell(f'sudo install -m644 {fixture}/fixture.py {BENCH}/fixture.py; sudo install -m644 {fixture}/fixture.service /etc/systemd/system/guardian-fixture.service; python3 {BENCH}/fixture.py init; sudo systemctl daemon-reload; sudo systemctl enable --now guardian-fixture')
        save('origem.json',dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),lynis_sha256=hashlib.sha256(lynis.read_bytes()).hexdigest(),platform=shell('. /etc/os-release; echo "$PRETTY_NAME"; uname -r')))
    def measure(phase):
        stage(phase)
        dest=out/phase;dest.mkdir(exist_ok=resume_refined and phase=='ativo-refinado')
        attempt=phase+('-recuperado' if resume_refined and phase=='ativo-refinado' else '')
        guest='/home/tester/'+attempt
        shell(f'mkdir -m700 {guest}; sudo mkdir -m700 /var/tmp/sg-lynis-{attempt}')
        raw='/var/tmp/sg-lynis-'+attempt
        shell(f'cd {BENCH}/lynis; sudo ./lynis audit system --quick --no-colors --log-file {raw}/audit.log --report-file {raw}/audit.dat > {guest}/stdout',timeout=3600)
        for fname in ['audit.log','audit.dat']:
            (dest/fname).write_text(shell('sudo cat '+raw+'/'+fname))
        fields=(dest/'audit.dat').read_text().splitlines()
        index=int(next(v.split('=',1)[1] for v in fields if v.startswith('hardening_index=')))
        save(phase+'/indice.json',dict(index=index,boot=shell('cat /proc/sys/kernel/random/boot_id').strip(),warnings=sum(v.startswith('warning[]=') for v in fields),suggestions=sum(v.startswith('suggestion[]=') for v in fields)))
        send(lab,vm,Path(__file__).with_name('three_phases_response.py').read_bytes(),
             'cat > /home/tester/sensor-qualification.py')
        send(lab,vm,(ROOT/'tests/response/retomada.py').read_bytes(), 'cat > /home/tester/incident-qualification.py')
        action='preparar' if phase=='antes' else 'conferir'
        for label,command in [('sensor', '/home/tester/sensor-qualification.py'),
                              ('incidente', f'/home/tester/incident-qualification.py {action} /home/tester/caso-reboot')]:
            r=lab.ssh(vm,f'cd {SRC}; {PY} {command}',check=False,timeout=240)
            save(phase+'/'+label+'.json',dict(exit=r.returncode,output=r.stdout.strip(),error=r.stderr[-900:]))
        if vm['name'].endswith('desktop'):
            process='xfce4-session' if vm['name'].startswith('debian') else 'gnome-shell'
            guicmd='systemctl is-active display-manager && pgrep -u tester -x '+process+' >/dev/null && ip route show default'
            r=lab.ssh(vm,guicmd,check=False,timeout=90)
            save(phase+'/sessao.json',dict(passed=r.returncode==0,process=process,output=r.stdout))
        h='companies/labs/sectors/validation/response45'
        # All exercises use local synthetic files, SQLite fixtures or component contracts.
        result=lab.ssh(vm,f'cd {SRC} && {PY} {h}/fase.py {guest}/suite',timeout=1200,check=False)
        for fname in ('api.json','sondas.json','exercicio.json','componentes.log','junit.xml','api-final.json','fase.json'):
            (dest/fname).write_text(shell(f'cat {guest}/suite/{fname}'))
        for fname,path in [('recuperacao',h+'/recuperacao_loja.py'),('deteccao','docs/lab/ensaio-debian13/deteccao.py')]:
            start=time.monotonic()
            doc=json.loads(shell(f'cd {SRC}; {PY} {path}'))
            save(phase+'/'+fname+'.json',dict(data=doc,elapsed_s=round(time.monotonic()-start,3)))
        with tempfile.TemporaryDirectory() as tmp:
            key=Path(tmp)/'negative'
            subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-f',str(key)],check=True)
            start=time.monotonic()
            reject=subprocess.run(['ssh','-F','/dev/null','-i',str(key),'-o','IdentitiesOnly=yes','-o','IdentityAgent=none','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+lab.config['known_hosts'],'-p',str(vm['port']),'tester@127.0.0.1','true'],capture_output=True,text=True,timeout=25)
            denied=reject.returncode==255 and 'Permission denied' in reject.stderr
            elapsed=round(time.monotonic()-start,3)
            positive=shell('id -un').strip()=='tester'
            save(phase+'/ssh.json',dict(untrusted_key_denied=denied,authorized_key_accepted=positive,elapsed_s=elapsed))
        save(phase+'/aceitacao.json',dict(suite_exit=result.returncode,ssh_passed=denied and positive))
    def profile(rollback):
        changes=[('ubuntu_profile_trial.py',c) for c in PROFILE]+[('ubuntu_report_trial.py --lab',c) for c in REPORT]
        for script,control in (reversed(changes) if rollback else changes):
            output=shell(f'cd {SRC}; sudo python3 lab/{script} {control} '+('--rollback' if rollback else ''))
            save(control+('-rollback' if rollback else '-aplicar')+'.json',json.loads(output))
        shell('sudo /usr/sbin/sshd -t')
    if resume_restored:
        if (out/'restaurado').exists() or not json.loads((out/'pacotes-restaurados.json').read_text()).get('published_package_inventory_restored'):
            raise RuntimeError('A fresh restored measurement requires the completed package rollback')
        before=json.loads((out/'ativo-refinado/indice.json').read_text())['boot']
        current=shell('cat /proc/sys/kernel/random/boot_id').strip()
        if current==before:raise RuntimeError('Rollback reboot not observed')
        (out/'catalogo-restaurado.txt').write_text(shell(f'python3 {fixture}/catalogo.py restored'))
        if not (out/'reboot-rollback.json').exists():
            save('reboot-rollback.json',dict(before=before,after=current,kernel=shell('uname -r').strip(),collection='reconnected'))
        measure('restaurado')
        stage('concluido')
        return
    if not (resume_active or resume_refined):
        if not resume:
            measure('antes')
        else:
            baseline=json.loads((out/'antes'/'aceitacao.json').read_text())
            recorded=json.loads((out/'antes'/'indice.json').read_text())
            if shell('cat /proc/sys/kernel/random/boot_id').strip()!=recorded['boot'] or not baseline['ssh_passed']:
                raise RuntimeError('Refused resume on a different boot or incomplete reference')
            shell('test ! -d ~/bench-transactions; sudo test ! -e /var/lib/guardian-three-phases')
        stage('ferramentas defensivas')
        for tool in ('three_phases_packages','three_phases_native'):
            send(lab,vm,Path(__file__).with_name(tool+'.py').read_bytes(),
                 'sudo tee '+BENCH+'/'+tool+'.py >/dev/null')
        with http.server.ThreadingHTTPServer(('127.0.0.1',0),AptProxy) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                cmd=['ssh','-F','/dev/null','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
                     '-o','UserKnownHostsFile='+lab.config['known_hosts'],'-o','ExitOnForwardFailure=yes',
                     '-i',lab.config['ssh_key'],'-p',str(vm['port']),'-R',
                     f'127.0.0.1:18988:127.0.0.1:{server.server_port}','tester@127.0.0.1',
                     'sudo env DEBIAN_FRONTEND=noninteractive python3 '+BENCH+'/three_phases_packages.py apply']
                result=subprocess.run(cmd,capture_output=True,text=True,timeout=3600)
                if result.returncode:raise RuntimeError(result.stderr[-1200:])
                save('pacotes-aplicar.json',json.loads(result.stdout))
            finally:server.shutdown()
        shell(f'cd {SRC}; sudo bash hardening/install.sh')
        (out/'catalogo-aplicar.txt').write_text(shell(f'python3 {fixture}/catalogo.py apply',timeout=900))
        profile(False)
        save('defesa-preparada.json',json.loads(shell('sudo python3 '+BENCH+'/three_phases_native.py prepare')))
        save('reboot-aplicacao.json',reboot_guest(lab,vm,timeout=600))
        (out/'catalogo-persistente.txt').write_text(shell(f'python3 {fixture}/catalogo.py rebooted'))
        measure('ativo')
        save('defesa-nativa.json',json.loads(shell('sudo python3 '+BENCH+'/three_phases_native.py verify')))
    elif resume_active:
        checkpoint=json.loads((out/'ativo'/'indice.json').read_text())
        if shell('cat /proc/sys/kernel/random/boot_id').strip()!=checkpoint['boot'] or not (out/'defesa-nativa.json').is_file():
            raise RuntimeError('Active checkpoint mismatch')
        shell('sudo test ! -e /var/lib/guardian-three-phases/schedule.json; test ! -e ~/bench-transactions/SG-03-KPTR-rollback.json')
    if not resume_refined:
        send(lab,vm,Path(__file__).with_name('three_phases_schedule.py').read_bytes(),
             'sudo tee '+BENCH+'/three_phases_schedule.py >/dev/null')
        save('integridade-agendada.json',json.loads(shell('sudo python3 '+BENCH+'/three_phases_schedule.py apply')))
    else:
        check=shell(f'sudo test -e /var/lib/guardian-three-phases/schedule.json; test ! -e ~/bench-transactions/SG-03-KPTR-rollback.json; python3 {fixture}/catalogo.py rebooted')
        (out/'controles-apos-recuperacao.txt').write_text(check)
        save('reinicio-de-recuperacao.json',dict(boot=shell('cat /proc/sys/kernel/random/boot_id').strip(),reason='Recuperação da VM após pressão de memória no host; mesmo disco e identidade SSH fixada.'))
    measure('ativo-refinado')
    save('agendamento-restaurado.json',json.loads(shell('sudo python3 '+BENCH+'/three_phases_schedule.py rollback')))
    save('defesa-removida.json',json.loads(shell('sudo python3 '+BENCH+'/three_phases_native.py undo')))
    profile(True)
    (out/'catalogo-rollback.txt').write_text(shell(f'python3 {fixture}/catalogo.py rollback'))
    save('pacotes-restaurados.json',json.loads(shell('sudo env DEBIAN_FRONTEND=noninteractive python3 '+BENCH+'/three_phases_packages.py rollback',timeout=1200)))
    save('reboot-rollback.json',reboot_guest(lab,vm,timeout=600))
    (out/'catalogo-restaurado.txt').write_text(shell(f'python3 {fixture}/catalogo.py restored'))
    measure('restaurado')
    stage('concluido')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ('manifest','output','lynis','wheels','libraries'):
        parser.add_argument(field,type=Path)
    parser.add_argument("--resume-before",action="store_true")
    parser.add_argument("--resume-active",action="store_true")
    parser.add_argument("--resume-refined",action="store_true")
    parser.add_argument("--resume-restored",action="store_true")
    a=parser.parse_args()
    run(a.manifest,a.output,a.lynis,a.wheels,a.libraries,a.resume_before,a.resume_active,a.resume_refined,a.resume_restored)
