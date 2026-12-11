"""Sonda da VM. A ativação opcional atende apenas as três NICs de ensaio."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def inventory(activate=None):
    active, links, blocks = [], {}, {}
    for device in Path("/sys/bus/pci/devices").glob("0000:00:*.0"):
        key = "pci:" + device.name[8:10]
        active.append(key)
        net = list(device.glob("virtio*/net/*"))
        if net and key in {"pci:14","pci:15","pci:16"}:
            if activate == key:
                subprocess.run(["ip","link","set","dev",net[0].name,"up"],check=True)
            try:
                links[key] = (net[0]/"carrier").read_text().strip()=="1"
            except OSError:
                links[key] = None
    for dev in Path("/sys/bus/usb/devices").glob("*"):
        if not (dev/"idVendor").exists():
            continue
        for addr in ("0b","0c","0d"):
            if "0000:00:"+addr+".0" in dev.resolve().parts:
                active.append("usb:"+addr+":"+(dev/"devpath").read_text().strip())
    for disk in Path("/sys/class/block").glob("sr*"):
        try:
            with (Path("/dev")/disk.name).open("rb",buffering=0) as stream:
                blocks[disk.name] = hashlib.sha256(stream.read(2048)).hexdigest()
        except OSError:
            blocks[disk.name] = None
    return {"ativos":sorted(active),"links":links,"blocos":blocks}


if __name__ == "__main__":
    print(json.dumps(inventory(sys.argv[2] if sys.argv[1:2]==["ativar"] else None)))
