"""Measure real guest suspend/resume through QMP on a disposable desktop."""
import argparse
import json
from pathlib import Path
import time

from desktop_console import Console
from manage import Lab


def measure(config):
    lab = Lab(config)
    vm, = lab.config["vms"]
    if not vm.get("desktop_vnc_port"):
        raise ValueError("Expected a desktop lab guest")
    before = lab.ssh(vm, "cat /proc/sys/kernel/random/boot_id").stdout.strip()
    with Console(config.parent / (vm["name"] + ".qmp")) as monitor:
        support = monitor.execute("query-current-machine")
        states = lab.ssh(vm, "cat /sys/power/state; cat /sys/power/mem_sleep", check=False)
        result = {"power_states": states.stdout.strip(), "machine": support, "passed": False}
        if not support.get("wakeup-suspend-support"):
            return dict(result, reason="Hypervisor reports no guest wakeup support")
        lab.ssh(vm, "sudo systemd-run --on-active=4s /usr/bin/systemctl suspend")
        for _ in range(90):
            if monitor.execute("query-status")["status"] == "suspended":
                break
            time.sleep(1)
        else:
            return dict(result, reason="Guest did not enter QEMU suspended state")
        monitor.execute("system_wakeup")
    for _ in range(50):
        reply = lab.ssh(vm, "cat /proc/sys/kernel/random/boot_id; systemctl is-active display-manager", check=False)
        if reply.returncode == 0 and reply.stdout.splitlines() == [before, "active"]:
            return dict(result, passed=True, same_boot=True, display_manager="active")
        time.sleep(2)
    return dict(result, reason="Graphical guest did not recover on the same boot")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("config", type=Path)
    p.add_argument("report", type=Path)
    a = p.parse_args()
    a.report.write_text(json.dumps(measure(a.config), indent=2))
