"""Topologia fixa exclusivamente virtual. A placa de gestão fica fora do catálogo."""
from dataclasses import dataclass
import hashlib
import json
import socket


@dataclass(frozen=True)
class Device:
    key: str
    title: str
    args: dict


DEVICES = (
    Device("rede", "Placa de rede secundária", dict(driver="virtio-net-pci", addr="11", netdev="isolada", romfile="")),
    Device("video", "Adaptador gráfico secundário", dict(driver="secondary-vga", addr="12")),
    Device("som", "Adaptador de áudio USB", dict(driver="usb-audio", bus="labusb.0", port="1", audiodev="silencio")),
    Device("usb", "Entrada USB (tablet)", dict(driver="usb-tablet", bus="labusb.0", port="2")),
    Device("rng", "Gerador de entropia virtio", dict(driver="virtio-rng-pci", addr="13")),
    Device("disco_usb", "Armazenamento USB somente leitura", dict(driver="usb-storage", bus="labusb.0", port="3", drive="flash")),
)


def marker(label):
    return (label.encode() + bytes(2048))[:2048]


def marker_visible(inventory, label):
    return hashlib.sha256(marker(label)).hexdigest() in inventory["blocos"].values()


class Monitor:
    def __init__(self, path):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(12)
        self.sock.connect(str(path))
        self.stream = self.sock.makefile("rwb")
        if "QMP" not in json.loads(self.stream.readline()):
            raise ValueError("Monitor QMP inesperado")
        self.command("qmp_capabilities")

    def command(self, operation, **arguments):
        self.stream.write(json.dumps({"execute": operation, "arguments": arguments}).encode() + b"\n")
        self.stream.flush()
        while True:
            reply = json.loads(self.stream.readline())
            if "error" in reply:
                raise RuntimeError(str(reply["error"]))
            if "return" in reply:
                return reply["return"]

    def close(self):
        self.stream.close()
        self.sock.close()
