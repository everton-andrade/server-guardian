"""Non-admin functional checks inside the owned Linux GNOME test session."""

import argparse
import json
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import time
import urllib.request
import wave


def run(argv, timeout=60):
    result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError("Desktop check failed: " + argv[0])
    return result.stdout


def session():
    candidates = []
    for line in run(["loginctl", "list-sessions", "--no-legend"]).splitlines():
        fields = line.split()
        if len(fields) > 2 and fields[1] == str(os.getuid()):
            values = dict(line.split("=", 1) for line in run([
                "loginctl", "show-session", fields[0], "-p", "Type", "-p", "Active", "-p", "Desktop"
            ]).splitlines() if "=" in line)
            if values.get("Type") in {"wayland", "x11"} and values.get("Active") == "yes":
                candidates.append(values)
    if not candidates:
        raise RuntimeError("No active graphical user session; SSH alone does not qualify desktop")
    run(["pgrep", "-u", str(os.getuid()), "-x", "gnome-shell"])
    return candidates[0]


def files_and_development(folder):
    original = folder / "source.txt"
    original.write_text("Guardian desktop file integrity\n")
    link = folder / "own-hardlink.txt"
    os.link(original, link)
    if link.stat().st_ino != original.stat().st_ino:
        raise RuntimeError("User-owned hardlink failed")
    fifo = folder / "own-fifo"
    os.mkfifo(fifo)
    writer = subprocess.Popen(["sh", "-c", 'printf SG_FIFO_OK > "$1"', "fifo-test", str(fifo)])
    try:
        result = subprocess.run(["cat", str(fifo)], capture_output=True, text=True, timeout=10, check=True)
        if result.stdout != "SG_FIFO_OK":
            raise RuntimeError("User-owned FIFO failed")
        writer.wait(timeout=10)
    finally:
        if writer.poll() is None:
            writer.kill()
            writer.wait()
    run(["python3", "-m", "venv", str(folder / "venv")])
    output = run([str(folder / "venv/bin/python"), "-c", "import json; print(json.dumps({'ok':True}))"])
    if json.loads(output)["ok"] is not True:
        raise RuntimeError("Python environment failed")
    run(["git", "init", "-q", str(folder / "repository")])
    (folder / "app.c").write_text('#include <stdio.h>\nint main(void) { int value=42; printf("SG_DEV_OK=%d\\n",value); return 0; }\n')
    run(["gcc", "-g", str(folder / "app.c"), "-o", str(folder / "app")])
    debug = run(["gdb", "-q", "--batch", "-ex", "break main", "-ex", "run", "-ex", "continue", str(folder / "app")])
    if "SG_DEV_OK=42" not in debug or "Breakpoint" not in debug:
        raise RuntimeError("User-space debugger failed")
    return dict(own_files=True, own_hardlinks=True, own_fifos=True, python_venv=True,
                git=True, c_compiler=True, userspace_gdb=True)


def printing(folder, phase):
    run(["lpstat", "-p", "PDF"])
    job = folder / "print.ps"
    job.write_text('%!PS-Adobe-3.0\n/Courier findfont 14 scalefont setfont\n72 720 moveto\n(Guardian Desktop ' + phase + ') show\nshowpage\n')
    submitted = run(["lp", "-d", "PDF", "-t", "Guardian-" + phase, str(job)])
    identifier = re.search(r"PDF-([0-9]+)", submitted)
    if not identifier:
        raise RuntimeError("No CUPS print job identifier")
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if "PDF-" + identifier[1] not in run(["lpstat", "-W", "not-completed", "-o", "PDF"]):
            pdfs = list((Path.home() / "PDF").glob("*.pdf"))
            if any(path.stat().st_mtime >= job.stat().st_mtime and path.read_bytes().startswith(b"%PDF-") for path in pdfs):
                return dict(cups_job=True, virtual_pdf=True, physical_printer="not_tested")
        time.sleep(2)
    raise RuntimeError("Virtual printer did not produce a PDF")


def audio(folder):
    sink = run(["pactl", "get-default-sink"]).strip()
    if not sink.startswith("alsa_output."):
        raise RuntimeError("No emulated ALSA output; Dummy Output is not an audio pass")
    path = folder / "tone.wav"
    rate = 16000
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        stream.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(2 * math.pi * 1000 * n / rate))) for n in range(rate)))
    run(["paplay", str(path)], timeout=30)
    return dict(emulated_output=sink, playback_command=True, host_capture="verify_after_guest_shutdown",
                physical_speaker="not_tested", microphone="not_tested")


def probe(phase, folder):
    if os.geteuid() == 0:
        raise ValueError("Desktop probes must run as the normal user")
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = dict(status="passed_vm_checks", phase=phase, uid=os.getuid(), session=session(),
                  boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                  scope="Normal-user software checks on emulated hardware; not a physical-device certification")
    release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
    report['platform'] = dict(ID=release.get('ID', '').strip('"'), VERSION_ID=release.get('VERSION_ID', '').strip('"'), kernel=run(['uname', '-r']).strip())
    userns = Path('/proc/sys/kernel/apparmor_restrict_unprivileged_userns')
    report["native_security"] = dict(
        apparmor_kernel_enabled=Path('/sys/module/apparmor/parameters/enabled').read_text().strip(),
        apparmor_service=run(["systemctl", "is-active", "apparmor"]).strip(),
        apparmor_userns_restriction=userns.read_text().strip() if userns.exists() else None,
    )
    report["development"] = files_and_development(folder)
    nm = run(["nmcli", "-t", "-f", "TYPE,STATE", "device", "status"])
    if "ethernet:connected" not in nm:
        raise RuntimeError("NetworkManager has no connected Ethernet device")
    run(["getent", "ahostsv4", "deb.debian.org" if report["platform"]["ID"] == "debian" else "archive.ubuntu.com"])
    with urllib.request.urlopen("http://127.0.0.1:18765/health/ready", timeout=5) as response:
        if json.load(response).get("status") != "ready":
            raise RuntimeError("Reference API not ready")
    report["network"] = dict(network_manager=True, ethernet_dns=True, local_api=True,
                             manager_observation=nm.strip(),
                             wifi="not_tested", bluetooth="not_tested")
    report["printing"] = printing(folder, phase)
    report["audio"] = audio(folder)
    (folder / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", action="store_true")
    parser.add_argument("--phase", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.lab or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", args.phase):
        parser.error("Owned lab only; --lab and a simple phase label required")
    print(json.dumps(probe(args.phase, args.output), indent=2))


if __name__ == "__main__":
    main()
