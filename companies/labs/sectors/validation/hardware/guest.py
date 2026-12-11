"""Inventário de dispositivos de teste e leitura de marcadores sintéticos."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def sample():
    usb = {}
    for dev in Path("/sys/bus/usb/devices").glob("*"):
        if "0000:00:0b.0" in str(dev.resolve()) and (dev / "idVendor").is_file():
            usb[(dev / "devpath").read_text().strip()] = dev.resolve()
    pci = Path("/sys/bus/pci/devices")
    result = {name: (pci / addr).exists() for name, addr in
              [("rede", "0000:00:11.0"), ("video", "0000:00:12.0"), ("rng", "0000:00:13.0")]}
    result.update({name: port in usb for name, port in [("som", "1"), ("usb", "2"), ("disco_usb", "3")]})
    blocks = {}
    for dev in Path("/sys/class/block").iterdir():
        path = dev.resolve()
        if dev.name.startswith("sr") or ("3" in usb and usb["3"] in path.parents):
            try:
                with (Path("/dev") / dev.name).open("rb", buffering=0) as stream:
                    blocks[dev.name] = hashlib.sha256(stream.read(2048)).hexdigest()
            except OSError:
                blocks[dev.name] = None
    interfaces = list((pci / "0000:00:11.0").glob("virtio*/net/*"))
    result["link"] = None
    if len(interfaces) == 1:
        try:
            result["link"] = (interfaces[0] / "carrier").read_text().strip() == "1"
        except OSError:
            pass
    result["blocos"] = blocks
    result["drivers"] = {name: (pci / addr / "driver").resolve().name if (pci / addr / "driver").exists() else None
                         for name, addr in [("rede", "0000:00:11.0"), ("video", "0000:00:12.0"), ("rng", "0000:00:13.0")]}
    for name, port in (("som", "1"), ("usb", "2"), ("disco_usb", "3")):
        result["drivers"][name] = sorted({link.resolve().name for link in usb[port].glob("*:*/driver")}) if port in usb else []
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["ativar-rede-teste"]:
        interfaces = list(Path("/sys/bus/pci/devices/0000:00:11.0").glob("virtio*/net/*"))
        if len(interfaces) != 1:
            raise RuntimeError("Interface secundária indisponível")
        subprocess.run(["ip", "link", "set", "dev", interfaces[0].name, "up"], check=True)
    print(json.dumps(sample()))
