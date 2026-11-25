"""Guest-local asynchronous lab jobs for trials that can interrupt SSH replies.

Not a broker or a product executor. Keeps the existing pinned SSH transport and
trial entry points; it neither changes a firewall nor grants production access.
"""

import json
from pathlib import Path
import shlex
import subprocess
import time
from uuid import uuid4

from fresh_install_acceptance import command

MODULES = frozenset({"scap_block_trial", "scap_access_block_trial", "scap_service_shell_trial", "scap_log_modes_trial"})
ACTIONS = frozenset({"apply", "verify", "rollback"})


class RemoteTrial:
    def __init__(self, lab, vm, source=Path("/home/tester/source-a/server-guardian")):
        self.lab, self.vm, self.source = lab, vm, Path(source)

    def run(self, module, action, timeout=240):
        restored_check = module == "scap_access_block_trial" and action == "verify-restored"
        if module not in MODULES or (action not in ACTIONS and not restored_check):
            raise ValueError("Unknown lab module or operation")
        if type(timeout) is not int or not 10 <= timeout <= 600:
            raise ValueError("Invalid lab deadline")
        name = "sg-trial-" + uuid4().hex
        folder = "/var/lib/sg-lab-acceptance/" + name
        command(self.lab, self.vm, "sudo install -d -m 0700 " + folder)
        body = (
            "umask 077; cd " + shlex.quote(str(self.source))
            + "; /usr/bin/python3 -m lab." + module + " --lab " + action
            + " >" + folder + "/result.json 2>" + folder + "/stderr; "
            + "code=$?; printf '%s' \"$code\" >" + folder + "/exit.tmp; "
            + "mv " + folder + "/exit.tmp " + folder + "/exit"
        )
        # Return the scheduling acknowledgement before the firewall can alter
        # this connection. Outcome is read over a new pinned SSH connection.
        command(self.lab, self.vm, "sudo systemd-run --collect --unit=" + name
                + " --on-active=2s /bin/sh -c " + shlex.quote(body))
        time.sleep(3)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                result = self.lab.ssh(self.vm, "sudo cat " + folder + "/exit", check=False, timeout=12)
                if result.returncode == 0:
                    if result.stdout.strip() != "0":
                        error = command(self.lab, self.vm, "sudo cat " + folder + "/stderr")
                        raise RuntimeError("Lab job failed: " + error[-1800:])
                    return json.loads(command(self.lab, self.vm, "sudo cat " + folder + "/result.json"))
            except subprocess.TimeoutExpired:
                pass
            time.sleep(2)
        raise TimeoutError("Lab outcome unavailable; use VM console/recovery. No firewall policy was relaxed.")
