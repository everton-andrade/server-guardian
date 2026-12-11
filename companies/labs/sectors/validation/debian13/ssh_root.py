"""Controle de SSH usado no perfil Debian XFCE do Labs."""
import argparse
import fcntl
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from lab import ubuntu_profile_trial as files
from lab.platforms import require_trial_platform


def execute(rollback=False):
    if require_trial_platform() != ("debian", "13"):
        raise SystemExit("Requer Debian 13")
    subprocess.run(["systemd-detect-virt", "--quiet", "--vm"], check=True)
    if not Path("/etc/systemd/system/guardian-fixture.service").is_file():
        raise SystemExit("Fixture da VM ausente")
    files.STATE.mkdir(mode=0o700, exist_ok=True)
    with (files.STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        files.STEPS = {"SSH-ROOT-LOGIN": {
            "/etc/ssh/sshd_config.d/00-sg-root-login.conf": "PermitRootLogin no\n"
        }}
        files.execute("SSH-ROOT-LOGIN", rollback)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", required=True, action="store_true")
    parser.add_argument("--rollback", action="store_true")
    execute(parser.parse_args().rollback)
