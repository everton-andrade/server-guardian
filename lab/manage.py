#!/usr/bin/env python3
"""Reuse locally provisioned QEMU VMs without downloads or new identities."""
import argparse
import fcntl
import json
import os
import socket
import subprocess
import time
from pathlib import Path


def desktop_arguments(vm, root):
    """Opt-in guest console; never expose VNC outside this lab computer."""
    port = vm.get("desktop_vnc_port")
    if port is None:
        return []
    if type(port) is not int or not 5901 <= port <= 5999:
        raise ValueError("desktop_vnc_port must be an integer between 5901 and 5999")
    video = vm.get("desktop_vga", "std")
    if video not in {"std", "virtio"}:
        raise ValueError("Unsupported desktop_vga")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", port))
    return ["-vnc", "127.0.0.1:" + str(port - 5900),
            "-qmp", "unix:" + str(root / (vm["name"] + ".qmp")) + ",server=on,wait=off",
            "-vga", video, "-device", "qemu-xhci,id=desktop-usb",
            "-device", "usb-tablet,bus=desktop-usb.0",
            "-device", "usb-kbd,bus=desktop-usb.0",
            "-audiodev", "wav,id=desktop-audio,path=" + str(root / (vm["name"] + "-audio.wav")),
            "-device", "intel-hda", "-device", "hda-output,audiodev=desktop-audio"]


class Lab:
    def __init__(self, manifest):
        self.config = json.loads(manifest.read_text())
        self.root = manifest.parent.resolve()
        self.environment = os.environ.copy()
        if self.config.get("library_path"):
            self.environment["LD_LIBRARY_PATH"] = self.config["library_path"]
            modules = Path(self.config["library_path"]) / "qemu"
            if modules.is_dir():
                self.environment["QEMU_MODULE_DIR"] = str(modules)
        self.root.mkdir(mode=0o700, exist_ok=True)

    def process(self, vm):
        try:
            pid = int((self.root / (vm["name"] + ".pid")).read_text())
            args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
            if self.config["qemu"].encode() in args and any(
                    b"file=" + vm["image"].encode() + b",format=qcow2" in a for a in args):
                return pid
        except (ValueError, OSError):
            pass
        return None

    def ssh(self, vm, command, check=True, timeout=12):
        return subprocess.run([
            "ssh", "-F", "/dev/null", "-p", str(vm["port"]), "-i", self.config["ssh_key"],
            "-o", "BatchMode=yes", "-o", "ConnectTimeout=4",
            "-o", "StrictHostKeyChecking=yes", "-o", "GlobalKnownHostsFile=/dev/null",
            "-o", "UserKnownHostsFile=" + self.config["known_hosts"],
            vm["user"] + "@127.0.0.1", command,
        ], capture_output=True, text=True, timeout=timeout, check=check)

    def up(self, vm):
        memory = vm.get("memory_mb", 640)
        if type(memory) is not int or not 640 <= memory <= 8192:
            raise ValueError("VM memory_mb must be an integer between 640 and 8192")
        if not self.process(vm):
            with socket.socket() as sock:
                sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                sock.bind(("127.0.0.1", vm["port"]))
            pidfile = self.root / (vm["name"] + ".pid")
            pidfile.unlink(missing_ok=True)
            drive = "file=" + vm["image"] + ",format=qcow2,if=virtio"
            if vm.get("desktop_vnc_port") is not None:
                drive += ",discard=unmap,detect-zeroes=unmap"
            arguments = [
                self.config["qemu"], "-L", self.config["firmware"],
                "-accel", "tcg", "-cpu", "max", "-m", str(memory), "-smp", "2",
                "-display", "none", "-serial", "file:" + str(self.root / (vm["name"] + ".console")),
                "-drive", drive,
                "-drive", "file=" + vm["seed"] + ",media=cdrom,readonly=on",
                "-netdev", f"user,id=n,hostfwd=tcp:127.0.0.1:{vm['port']}-:22",
                "-device", "virtio-net-pci,netdev=n,romfile=",
                "-daemonize", "-pidfile", str(pidfile),
            ]
            arguments += desktop_arguments(vm, self.root)
            subprocess.run(arguments, env=self.environment, check=True)
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            try:
                if self.ssh(vm, "true", check=False).returncode == 0:
                    print(vm["name"], "ready", flush=True)
                    return
            except subprocess.TimeoutExpired:
                pass
            time.sleep(2)
        raise RuntimeError(vm["name"] + " SSH readiness timeout")

    def down(self, vm):
        if not self.process(vm):
            print(vm["name"], "stopped")
            return
        try:
            result = self.ssh(vm, "sudo systemctl poweroff", check=False)
        except subprocess.TimeoutExpired:
            result = None
        deadline = time.monotonic() + 90
        while self.process(vm) and time.monotonic() < deadline:
            time.sleep(1)
        if self.process(vm):
            detail = (result.stderr[-300:] if result is not None else "SSH shutdown acknowledgement timed out")
            raise RuntimeError(vm["name"] + " still running after shutdown request: " + detail)
        print(vm["name"], "stopped", flush=True)

    def checkpoint(self, vm, action, name):
        if self.process(vm):
            raise RuntimeError("Pare a VM antes de snapshot ou restore")
        operation = "-c" if action == "snapshot" else "-a"
        subprocess.run([self.config["qemu_img"], "snapshot", operation, name, vm["image"]],
                       check=True, env=self.environment)
        print(vm["name"], action, name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("action", choices=["status", "up", "down", "check", "snapshot", "restore"])
    parser.add_argument("--vm", action="append", help="Omit to select all VMs")
    parser.add_argument("--checkpoint", default="prepared")
    parser.add_argument("--confirm", action="store_true")
    args = parser.parse_args()
    lab = Lab(args.manifest.resolve())
    if args.vm and not set(args.vm) <= {v["name"] for v in lab.config["vms"]}:
        parser.error("VM desconhecida")
    if args.action == "restore" and not args.confirm:
        parser.error("Restore substitui o disco pela versão do checkpoint. Use --confirm")
    with (lab.root / ".manage.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        selected = [vm for vm in lab.config["vms"] if not args.vm or vm["name"] in args.vm]
        if args.action in ("snapshot", "restore") and any(lab.process(vm) for vm in selected):
            parser.error("Pare todas as VMs selecionadas antes de alterar checkpoints")
        for vm in selected:
            if args.vm and vm["name"] not in args.vm:
                continue
            if args.action == "status":
                print(vm["name"], "running" if lab.process(vm) else "stopped", vm["group"], vm["port"])
            elif args.action == "check":
                print(vm["name"], lab.ssh(vm, "uname -r; cat /proc/sys/kernel/random/boot_id").stdout.strip())
            elif args.action in ("snapshot", "restore"):
                lab.checkpoint(vm, args.action, args.checkpoint)
            else:
                getattr(lab, args.action)(vm)


if __name__ == "__main__":
    main()
