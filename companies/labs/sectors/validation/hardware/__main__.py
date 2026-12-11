"""Bancada de estabilidade de hardware virtual para Debian CLI."""
import argparse
import base64
import hashlib
import html
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

from companies.labs import laboratory
from .advice import advice, usb_table
from .devices import DEVICES, Monitor, marker, marker_visible

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save(out, report):
    payload = json.dumps(report, indent=2, ensure_ascii=False)
    temp = out / "resultado.tmp"
    temp.write_text(payload)
    temp.replace(out / "resultado.json")
    page = ['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Guardian Labs | Estabilidade</title><main style="max-width:52em;margin:2em auto;font:17px/1.5 system-ui"><h1>Estabilidade de hardware no Debian</h1>']
    for case in report["casos"]:
        page.append(f'<h2>{html.escape(case["titulo"])}</h2><p>{html.escape(case["resultado"])}</p>')
        page.append("<p>Se acontecer no seu computador — " + html.escape(advice(case["titulo"])) + "</p>")
        phases = case["fases"]
        if set(phases) == {"antes", "falha", "restaurado"} and all(phase["api"]["anonymous_status"] == 401 and
                                    phase["api"]["invalid_status"] == 401 and
                                    phase["api"]["checks"]["authenticated_data"] for phase in phases.values()):
            page.append('<p><strong>Consulta sem credencial bloqueada.</strong> A API de teste recusou o acesso anônimo e o token inválido e manteve a leitura autorizada nas três fases de ' + html.escape(case["titulo"]) + '.</p>')
    page.append(usb_table(report.get("modo_alerta_usb", [])))
    if report.get("apos_reboot"):
        page.append('<p><strong>Serviço restabelecido após reinicialização.</strong> Uma nova sessão SSH e uma leitura autenticada confirmaram a volta da API com seus 100 pedidos.</p>')
    page.append('<p>As verificações de acesso consultam uma API de laboratório e abrem uma sessão SSH. O banco e a interface de gestão usam dispositivos separados dos periféricos em teste. A evidência de cada fase está no JSON. O ensaio mede desconexões no barramento virtual e leitura de mídias. Desgaste físico, áudio reproduzido, pixels exibidos e vulnerabilidades de firmware exigem outras medições.</p>')
    page.append('<p>Estado da campanha — ' + html.escape(report["estado"]) + '</p></main></html>')
    (out / "relatorio.html").write_text("".join(page))


class Trial:
    def __init__(self, lab, vm, monitor, out, report, scratch):
        self.lab, self.vm, self.qmp = lab, vm, monitor
        self.out, self.report, self.scratch = out, report, scratch

    def ssh(self, command):
        return self.lab.ssh(self.vm, command, timeout=25).stdout.strip()

    def setup(self):
        self.ssh("sudo systemctl isolate multi-user.target && systemctl is-active --quiet multi-user.target && ! systemctl is-active --quiet graphical.target")
        self.report["debian"] = self.ssh("cat /etc/debian_version")
        self.report["kernel"] = self.ssh("uname -r")
        self.report["modo"] = "multi-user.target"
        self.ssh("test ! -e ~/guardian-hardware && test ! -e ~/.guardian-comparativo && mkdir -m700 ~/guardian-hardware")
        for file in (HERE / "guest.py", HERE / "io_probe.py", ROOT / "docs/lab/ensaio-debian13/fixture.py"):
            data = base64.b64encode(file.read_bytes()).decode()
            self.ssh(f"echo {data} | base64 -d > ~/guardian-hardware/{file.name}")
        unit = (ROOT / "docs/lab/ensaio-debian13/fixture.service").read_text().replace(
            "/opt/guardian-bench/fixture.py", "/home/tester/guardian-hardware/fixture.py")
        data = base64.b64encode(unit.encode()).decode()
        self.ssh("test ! -e /etc/systemd/system/guardian-hardware-api.service && "
                 "python3 ~/guardian-hardware/fixture.py init && "
                 f"echo {data} | base64 -d | sudo tee /etc/systemd/system/guardian-hardware-api.service >/dev/null && "
                 "sudo systemctl set-default multi-user.target && sudo systemctl daemon-reload && "
                 "sudo systemctl enable --now guardian-hardware-api")
        self.report["boot_inicial"] = self.ssh("cat /proc/sys/kernel/random/boot_id")

    def check_access(self):
        if shutil.disk_usage(self.scratch).free < 256 * 2**20 or shutil.disk_usage(self.out).free < 32 * 2**20:
            raise RuntimeError("Reserva de rollback insuficiente")
        raw = self.ssh("id -un && python3 ~/guardian-hardware/fixture.py probe").splitlines()
        probe = json.loads(raw[1])
        required = {"health", "anonymous_denied", "invalid_token_denied", "authenticated_data", "restored_data"}
        if (raw[0] != "tester" or probe["rows"] != 100 or set(probe["checks"]) != required
                or not all(value is True for value in probe["checks"].values())
                or probe["anonymous_status"] != 401 or probe["invalid_status"] != 401):
            raise RuntimeError("Falha na API ou no acesso de gestão")
        return {"ssh": raw[0], "api": probe}

    def observe(self, predicate):
        for _ in range(12):
            value = json.loads(self.ssh("sudo python3 ~/guardian-hardware/guest.py"))
            if predicate(value):
                return {"inventario": value, **self.check_access()}
            time.sleep(.3)
        self.report["ultima_observacao"] = value
        raise RuntimeError("O Debian não confirmou a transição esperada")

    def cycle(self, title, present, remove, restore, *, absent=None):
        started = time.monotonic()
        case = {"titulo": title, "resultado": "Inconclusivo", "fases": {}}
        self.report["casos"].append(case)
        save(self.out, self.report)
        phases = case["fases"]
        phases["antes"] = self.observe(present)
        save(self.out, self.report)
        remove()
        phases["falha"] = self.observe(absent or (lambda sample: not present(sample)))
        save(self.out, self.report)
        restore()
        phases["restaurado"] = self.observe(present)
        case["duracao_ciclo_s"] = round(time.monotonic() - started, 3)
        case["resultado"] = "Falha observada e recuperação confirmada. API e acesso do operador preservados nas três verificações."
        save(self.out, self.report)
        print(title, "validado", flush=True)

    def exercise(self):
        self.setup()
        self.check_access()
        for device in DEVICES:
            def attach():
                self.qmp.command("device_add", id="lab-" + device.key, **device.args)
            attach()
            def present(value):
                if device.key == "disco_usb" and value[device.key]:
                    if not marker_visible(value, "guardian-flash"):
                        return False
                return value[device.key]
            self.cycle(device.title, present,
                       lambda: self.qmp.command("device_del", id="lab-" + device.key), attach,
                       absent=lambda sample: not sample[device.key])
            if device.key == "rede":
                self.ssh("sudo python3 ~/guardian-hardware/guest.py ativar-rede-teste")
                self.cycle("Perda de link com a placa presente",
                           lambda sample: sample["link"] is True,
                           lambda: self.qmp.command("set_link", name="isolada", up=False),
                           lambda: self.qmp.command("set_link", name="isolada", up=True),
                           absent=lambda sample: sample["rede"] and sample["link"] is False)
        for label in ("cd", "dvd"):
            media = self.scratch / (label + ".raw")
            def insert():
                self.qmp.command("blockdev-change-medium", id="optico", filename=str(media), format="raw", force=True)
            insert()
            def eject():
                self.qmp.command("blockdev-open-tray", id="optico", force=True)
                self.qmp.command("blockdev-remove-medium", id="optico")
            self.cycle("Leitor óptico com mídia " + label.upper(), lambda sample: marker_visible(sample, label), eject, insert)

        self.io_cycle()
        self.reboot()

    def reboot(self):
        previous = self.report["boot_inicial"]
        self.lab.ssh(self.vm, "sudo systemctl reboot", check=False)
        for _ in range(120):
            try:
                response = self.lab.ssh(self.vm, "systemctl is-active --quiet guardian-hardware-api && cat /proc/sys/kernel/random/boot_id",
                                        check=False, timeout=6)
                if response.returncode == 0 and response.stdout.strip() != previous:
                    self.report["boot_final"] = response.stdout.strip()
                    break
            except subprocess.TimeoutExpired:
                pass
            time.sleep(1)
        else:
            raise RuntimeError("Acesso e API não confirmados após reinicialização")
        self.report["apos_reboot"] = self.observe(
            lambda sample: all(sample[device.key] for device in DEVICES)
            and marker_visible(sample, "dvd") and marker_visible(sample, "guardian-flash"))
        save(self.out, self.report)

    def io_cycle(self):
        helper = "sudo python3 ~/guardian-hardware/io_probe.py "
        self.ssh(helper + "criar")
        case = {"titulo": "Falha de leitura no dispositivo de blocos", "resultado": "Inconclusivo", "fases": {}}
        self.report["casos"].append(case)
        try:
            for phase, action, expected in (("antes", None, "zeros"), ("falha", "falhar", "EIO"),
                                            ("restaurado", "restaurar", "zeros")):
                if action:
                    self.ssh(helper + action)
                observed = json.loads(self.ssh(helper + "ler"))
                case["fases"][phase] = {"leitura": observed, **self.check_access()}
                save(self.out, self.report)
                if observed != expected:
                    raise RuntimeError("Leitura de bloco divergente")
        finally:
            self.ssh(helper + "remover")
        case["resultado"] = "Erro de leitura EIO observado. Leitura restabelecida e dados da API preservados."
        save(self.out, self.report)


def campaign(args):
    out = args.output.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    lab = laboratory(args.manifest.resolve())
    selected = [vm for vm in lab.config["vms"] if vm["name"] == args.vm]
    if len(selected) != 1 or selected[0]["user"] != "tester":
        raise ValueError("Selecione uma única VM de laboratório com usuário tester")
    vm = selected[0]
    if lab.process(vm):
        raise ValueError("A VM de origem precisa estar desligada")
    base = Path(vm["image"]).resolve(strict=True)
    report = {"estado": "Em andamento", "casos": [], "imagem_antes": digest(base)}
    save(out, report)
    try:
        with tempfile.TemporaryDirectory(dir=args.scratch, prefix="sg-hw-") as folder:
            work = Path(folder).resolve()
            if shutil.disk_usage(work).free < 512 * 2**20:
                raise RuntimeError("Espaço insuficiente para overlay e reserva")
            overlay = work / "teste.qcow2"
            subprocess.run([lab.config["qemu_img"], "create", "-q", "-f", "qcow2", "-F", "qcow2", "-b", str(base), str(overlay)], check=True, env=lab.environment)
            for label in ("cd", "dvd", "guardian-flash"):
                with (work / (label + ".raw")).open("wb") as file:
                    file.write(marker(label))
                    file.truncate(1024 * 1024)
            args_vm = [lab.config["qemu"], "-L", lab.config["firmware"], "-accel", "tcg", "-cpu", "max", "-smp", "2", "-m", "896", "-display", "none", "-serial", "none",
                       "-qmp", f"unix:{work}/qmp,server=on,wait=off",
                       "-drive", f"file={overlay},if=virtio,format=qcow2",
                       "-drive", f"file={vm['seed']},media=cdrom,readonly=on",
                       "-netdev", f"user,id=gestao,restrict=on,hostfwd=tcp:127.0.0.1:{vm['port']}-:22",
                       "-device", "virtio-net-pci,netdev=gestao,romfile=",
                       "-netdev", "user,id=isolada,restrict=on", "-device", "qemu-xhci,id=labusb,addr=0b",
                       "-audiodev", "none,id=silencio", "-device", "ide-cd,id=optico,bus=ide.0,unit=1",
                       "-blockdev", json.dumps({"driver":"raw","node-name":"flash","read-only":True,"file":{"driver":"file","filename":str(work/"guardian-flash.raw")}})]
            if args.multiplacas:
                args_vm.extend(["-device", "qemu-xhci,id=usb2,addr=0c", "-device", "qemu-xhci,id=usb3,addr=0d",
                                "-device", "ide-cd,id=optico2,bus=ide.1,unit=1"])
                for i in (2, 3):
                    args_vm.extend(["-netdev", f"user,id=isolada{i},restrict=on"])
                flash = work / "flash2.raw"
                flash.write_bytes(marker("flash2") + bytes(1024 * 1024 - 2048))
                args_vm.extend(["-blockdev", json.dumps({"driver":"raw","node-name":"flash2","read-only":True,
                                                        "file":{"driver":"file","filename":str(flash)}})])
            with (out / "qemu.log").open("w") as log:
                proc = subprocess.Popen(args_vm, env=lab.environment, stderr=log, stdout=log)
                monitor = None
                try:
                    for _ in range(150):
                        if proc.poll() is not None:
                            raise RuntimeError("QEMU terminou. Consulte qemu.log")
                        try:
                            if lab.ssh(vm, "true", check=False, timeout=6).returncode == 0:
                                break
                        except subprocess.TimeoutExpired:
                            pass
                        time.sleep(1)
                    else:
                        raise RuntimeError("SSH de gestão indisponível")
                    monitor = Monitor(work / "qmp")
                    trial = Trial(lab, vm, monitor, out, report, work)
                    if args.multiplacas:
                        from .multiple import exercise
                        exercise(trial)
                    else:
                        trial.exercise()
                    lab.ssh(vm, "sudo systemctl poweroff", check=False, timeout=25)
                    proc.wait(timeout=90)
                finally:
                    if monitor:
                        monitor.close()
                    if proc.poll() is None:
                        proc.terminate()
                        proc.wait(timeout=30)
        report["estado"] = "Concluída"
    except BaseException as error:
        report["estado"] = "Interrompida — " + str(error)
        raise
    finally:
        report["imagem_depois"] = digest(base)
        if report["imagem_antes"] != report["imagem_depois"]:
            report["estado"] = "Alerta — imagem de origem divergente"
        save(out, report)
    return int(report["estado"] != "Concluída")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--vm", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--multiplacas", action="store_true", help="Alternar falhas entre periféricos simultâneos")
    raise SystemExit(campaign(parser.parse_args()))
