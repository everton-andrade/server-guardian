"""Real guest reboots without moving an ephemeral VM disk between host namespaces."""
import subprocess
import time
from uuid import UUID


def reboot_guest(lab, vm, timeout=420):
    before = lab.ssh(vm, 'cat /proc/sys/kernel/random/boot_id', timeout=30).stdout.strip()
    UUID(before)
    try:
        result = lab.ssh(vm, 'sudo systemctl reboot', check=False, timeout=15)
        if result.returncode not in (0, 255):
            raise RuntimeError('Guest refused reboot')
    except subprocess.TimeoutExpired:
        pass
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = lab.ssh(vm, 'cat /proc/sys/kernel/random/boot_id; uname -r', check=False, timeout=12)
            lines = result.stdout.splitlines()
            if result.returncode == 0 and len(lines) == 2 and lines[0] != before:
                UUID(lines[0])
                return dict(before=before, after=lines[0], kernel=lines[1])
        except subprocess.TimeoutExpired:
            pass
        time.sleep(3)
    raise RuntimeError('A different guest boot ID was not observed before the deadline')
