"""Falhas em um alvo por vez com os pares simultaneamente enumerados no Debian."""
import base64
import json
from pathlib import Path
import subprocess
import time


def devices():
    rows = []
    for i in range(5):
        if i < 4:
            rows.append((f"Vídeo {i+1}", f"pci:{16+i:02x}", dict(driver="secondary-vga", addr=f"{16+i:02x}")))
        if i < 3:
            rows.append((f"Rede {i+1}", f"pci:{20+i:02x}", dict(driver="virtio-net-pci", addr=f"{20+i:02x}", netdev=["isolada","isolada2","isolada3"][i], romfile="")))
        hub, port = (0, i+1) if i < 3 else (1, i-2)
        buses = ["labusb.0", "usb2.0", "usb3.0"]
        rows.append((f"Som {i+1}", f"usb:{11+hub:02x}:{port}", dict(driver="usb-audio", bus=buses[hub], port=str(port), audiodev="silencio")))
        if i < 2:
            rows.append((f"Entrada USB {i+1}", f"usb:0c:{3+i}", dict(driver="usb-tablet", bus="usb2.0", port=str(3+i))))
            rows.append((f"Disco USB {i+1}", f"usb:0d:{1+i}", dict(driver="usb-storage", bus="usb3.0", port=str(1+i), drive=["flash","flash2"][i])))
            rows.append((f"Entropia {i+1}", f"pci:{24+i:02x}", dict(driver="virtio-rng-pci", addr=f"{24+i:02x}")))
    return rows


def exercise(trial):
    from .__main__ import save
    trial.setup()
    trial.check_access()
    here = Path(__file__).resolve().parent
    for path in (here/"multi_guest.py", here.parents[3]/"platform/sectors/interface/usb_status.py"):
        blob = base64.b64encode(path.read_bytes()).decode()
        trial.ssh(f"echo {blob} | base64 -d > ~/guardian-hardware/{path.name}")
    q = trial.qmp.command
    rows = devices()
    known = {key for _,key,_ in rows}
    def attach(idx):
        q("device_add", id=f"ensaio{idx}", **rows[idx][2])
    for idx in range(len(rows)):
        attach(idx)
    optical = [("cd","optico"),("dvd","optico2")]
    def insert(label, ident):
        q("blockdev-change-medium", id=ident, filename=str(trial.scratch/(label+".raw")), format="raw", force=True)
    for label, ident in optical:
        insert(label, ident)
    from .devices import marker_visible
    def wait(expected, media=("cd","dvd"), carrier=None):
        for _ in range(15):
            sample = json.loads(trial.ssh("sudo python3 ~/guardian-hardware/multi_guest.py"))
            alive = known.intersection(sample["ativos"])
            if alive == expected and all(marker_visible(sample, label) == (label in media) for label in ("cd","dvd")):
                if carrier is None or sample["links"].get(carrier[0]) is carrier[1]:
                    return {"inventario":sample, **trial.check_access()}
            time.sleep(.4)
        trial.report["ultima_observacao"] = sample
        raise RuntimeError("Alvo ou pares divergentes")
    def cycle(title, drop, recover, failure, healthy=None):
        case = {"titulo":title, "resultado":"Inconclusivo", "fases":{}}
        trial.report["casos"].append(case)
        healthy = healthy or (lambda:wait(known))
        for phase, action, probe in (("antes",None,healthy), ("falha",drop,failure), ("restaurado",recover,healthy)):
            if action:
                action()
            case["fases"][phase] = probe()
            save(trial.out, trial.report)
        case["resultado"]="Alvo recuperado. Demais dispositivos enumerados e acesso autorizado preservado."
        print(title,flush=True)
    for idx,(title,key,args) in enumerate(rows):
        cycle(title+" — desconexão", lambda:q("device_del",id=f"ensaio{idx}"),lambda:attach(idx),lambda:wait(known-{key}))
        if title.startswith("Rede"):
            trial.ssh("sudo python3 ~/guardian-hardware/multi_guest.py ativar "+key)
            cycle(title+" — perda de link", lambda:q("set_link",name=args["netdev"],up=False),
                  lambda:q("set_link",name=args["netdev"],up=True),lambda:wait(known,carrier=(key,False)),
                  healthy=lambda:wait(known,carrier=(key,True)))
    for label,ident in optical:
        def eject():
            q("blockdev-open-tray", id=ident, force=True)
            q("blockdev-remove-medium", id=ident)
        cycle("Leitor "+label.upper()+" — ejeção",eject,lambda:insert(label,ident),lambda:wait(known,media={"cd","dvd"}-{label}))
    trial.io_cycle()
    trial.report["modo_alerta_usb"] = json.loads(trial.ssh("python3 ~/guardian-hardware/usb_status.py --json"))
    trial.lab.ssh(trial.vm,"sudo systemctl reboot",check=False)
    for _ in range(120):
        try:
            boot=trial.ssh("systemctl is-active --quiet guardian-hardware-api && cat /proc/sys/kernel/random/boot_id")
            if boot != trial.report["boot_inicial"]:
                trial.report["boot_final"]=boot
                break
        except (OSError, subprocess.SubprocessError):
            pass
        time.sleep(1)
    else:
        raise RuntimeError("Reboot sem confirmação")
    trial.report["apos_reboot"]=wait(known)
