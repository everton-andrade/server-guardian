"""Test real GDM password login and a persistent keyring across a disposable VM reboot."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import time

from desktop_console import Console
from fresh_install_acceptance import Lab, send
from guest_reboot import reboot_guest


def form(console, path, pattern, timeout=150):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        console.screenshot(path)
        text = subprocess.run(["tesseract", str(path), "stdout", "--psm", "11"],
                              capture_output=True, text=True, env=dict(os.environ, OMP_THREAD_LIMIT="1")).stdout
        if re.search(pattern, text, re.IGNORECASE):
            return
        time.sleep(3)
    raise RuntimeError("Expected GDM field unavailable")


def authenticate(lab, vm, account, password, path):
    for _ in range(60):
        if lab.ssh(vm, "pgrep -u gdm -x gnome-shell", check=False).returncode == 0:
            break
        time.sleep(2)
    # Noble's packaged GDM profile can omit the system gdm database.
    lab.ssh(vm, r"""set -eu
uid=$(id -u gdm)
pid=$(pgrep -u gdm -x gnome-shell | head -1)
addr=$(sudo cat /proc/$pid/environ | tr '\000' '\n' | sed -n 's/^DBUS_SESSION_BUS_ADDRESS=//p')
sudo -H -u gdm env XDG_RUNTIME_DIR=/run/user/$uid DCONF_PROFILE=gdm DBUS_SESSION_BUS_ADDRESS="$addr" gsettings set org.gnome.login-screen disable-user-list true
""")
    with Console(lab.root / (vm["name"] + ".qmp")) as monitor:
        monitor.keys("shift")
        form(monitor, path, r"Username|User name|Log-in name")
        monitor.type_text(account)
        monitor.keys("ret")
        form(monitor, path, r"Password")
        monitor.type_text(password)
        monitor.keys("ret")
    for _ in range(60):
        if lab.ssh(vm, "pgrep -u " + account + " -x gnome-shell", check=False).returncode == 0:
            return
        time.sleep(2)
    raise RuntimeError("GDM did not start the authenticated user's session")


def test(config, output):
    lab = Lab(config)
    vm, = lab.config["vms"]
    if vm["name"] != "ubuntu-desktop":
        raise ValueError("Ubuntu Desktop disposable guest required")
    prefix = "/etc/dconf/db/gdm.d"
    account = "sgclient" + secrets.token_hex(2)
    password = secrets.token_hex(10)
    report = {"passed": False, "method": "GDM via QEMU keyboard and login keyring via Secret Service"}
    def cmd(body, timeout=120):
        return lab.ssh(vm, "set -eu; " + body, timeout=timeout).stdout.strip()
    cmd(f"sudo useradd -m -s /bin/bash {account}")
    send(lab, vm, f"{account}:{password}\n".encode(), "sudo chpasswd")
    send(lab, vm, Path(__file__).with_name("role_login_keyring.py").read_bytes(),
         f"sudo -u {account} tee /home/{account}/marker.py >/dev/null")
    def marker(action):
        return cmd(f'sudo -u {account} env DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u {account})/bus '
                   f'python3 /home/{account}/marker.py {action}')
    cmd(f"test ! -e {prefix}/99-sg-lab-form; sudo test ! -e /var/lib/sg-qualification-lab/gdm-before-login; "
        "sudo install -d -m 0700 /var/lib/sg-qualification-lab; sudo install -m 0600 /etc/gdm3/custom.conf /var/lib/sg-qualification-lab/gdm-before-login; "
        "test -f /usr/share/dconf/profile/gdm || test -f /etc/dconf/profile/gdm")
    try:
        cmd("sudo -H -u gdm env DCONF_PROFILE=gdm dbus-run-session -- dconf read "
            "/org/gnome/login-screen/disable-user-list | sudo tee /var/lib/sg-qualification-lab/user-list >/dev/null")
        cmd(f"sudo mkdir -p {prefix}; printf '%s\\n' '[org/gnome/login-screen]' 'disable-user-list=true' "
            f"| sudo tee {prefix}/99-sg-lab-form >/dev/null; sudo dconf update; "
            "sudo sed -i 's/^AutomaticLoginEnable=.*/AutomaticLoginEnable=false/' /etc/gdm3/custom.conf; "
            "sudo systemctl daemon-reload")
        report["greeter_boot"] = reboot_guest(lab, vm)
        with tempfile.TemporaryDirectory(dir=lab.root) as tmp:
            screen = Path(tmp) / "form.png"
            authenticate(lab, vm, account, password, screen)
            report["first_login"] = True
            report["create"] = marker("create")
            output.write_text(json.dumps(report, indent=2))
            report["boot"] = reboot_guest(lab, vm)
            authenticate(lab, vm, account, password, screen)
            report["second_login"] = True
            report["read"] = marker("read")
            report["remove"] = marker("remove")
            report["passed"] = True
    except Exception as exc:
        report["error"] = type(exc).__name__ + ": " + str(exc)[:300]
        raise
    finally:
        output.write_text(json.dumps(report, indent=2))
        cmd(f"sudo rm -f {prefix}/99-sg-lab-form; sudo dconf update; "
            'saved=$(sudo cat /var/lib/sg-qualification-lab/user-list); '
            'if [ -n "$saved" ]; then sudo -H -u gdm env DCONF_PROFILE=gdm dbus-run-session -- '
            'dconf write /org/gnome/login-screen/disable-user-list "$saved"; '
            'else sudo -H -u gdm env DCONF_PROFILE=gdm dbus-run-session -- '
            'dconf reset /org/gnome/login-screen/disable-user-list; fi; '
            'sudo rm /var/lib/sg-qualification-lab/user-list; '

            "sudo install -m 0644 /var/lib/sg-qualification-lab/gdm-before-login /etc/gdm3/custom.conf; sudo systemctl restart gdm3; sudo rm /var/lib/sg-qualification-lab/gdm-before-login")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("config", type=Path)
    p.add_argument("report", type=Path)
    args = p.parse_args()
    test(args.config, args.report)
