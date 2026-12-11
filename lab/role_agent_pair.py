"""Run an authenticated Ubuntu Controller to desktop Agent exchange in two lab VMs."""
import argparse
import json
from pathlib import Path
import subprocess
import time

from fresh_install_acceptance import Lab, send

SRC = "$HOME/sg-role/src/sg-module00-controller-agent-v0.1"
ENV = f'export PYTHONPATH="{SRC}:$HOME/sg-role/libs"; '
BASE = "$HOME/sg-role/pair"


def guest(config):
    lab = Lab(config)
    vm, = lab.config["vms"]
    return lab, vm


def run(controller, desktop, port, report, *, guest_gateway=False):
    server, sv = guest(controller)
    client, cv = guest(desktop)
    name = cv["name"]
    if name not in ("ubuntu-desktop", "debian-desktop"):
        raise ValueError("Expected lab desktop")
    state = BASE + "/" + name
    def call(lab, vm, cmd):
        proc = lab.ssh(vm, "set -eu; " + ENV + cmd, timeout=100, check=False)
        if proc.returncode:
            raise RuntimeError(proc.stderr[-1500:])
        return proc.stdout.strip()

    pub = call(server, sv, f'mkdir -p {state}; cd {state}; '
               'if [ ! -f id/identity.json ]; then python3 -m sg00.provision controller-init --state id >/dev/null; fi; '
               'if [ ! -f transport ]; then ssh-keygen -q -t ed25519 -N "" -f transport; fi; cat id/identity.json')
    send(client, cv, pub.encode(), f'mkdir -p {BASE}; cat > {BASE}/controller.json')
    agent = call(client, cv, f'cd {BASE}; if [ ! -f id/identity.json ]; then '
                 'python3 -m sg00.provision agent-init --state id --controller-public controller.json >/dev/null; fi; cat id/identity.json')
    send(server, sv, agent.encode(), f'cat > {state}/agent.json')
    entry = ('#!/bin/sh\n' + ENV + 'exec python3 -m sg00.agent --state ' + BASE + '/id\n')
    send(client, cv, entry.encode(), f'cat > {BASE}/entry; chmod 700 {BASE}/entry')
    key = call(server, sv, f'cat {state}/transport.pub')
    auth = f'restrict,command="/home/tester/sg-role/pair/entry" {key}\n'
    send(client, cv, auth.encode(), 'line=$(cat); grep -qxF "$line" ~/.ssh/authorized_keys || '
         'printf "%s\n" "$line" >> ~/.ssh/authorized_keys')
    host = Path(client.config["known_hosts"]).read_text().split()
    address = "10.0.2.2" if guest_gateway else "127.0.0.1"
    if guest_gateway:
        port = cv["port"]
    send(server, sv, f'[{address}]:{port} {host[1]} {host[2]}\n'.encode(), f'cat > {state}/hosts')
    sshconfig = (f'Host default\n HostName {address}\n Port {port}\n User tester\n'
                 f' IdentityFile ~/sg-role/pair/{name}/transport\n IdentitiesOnly yes\n')
    send(server, sv, sshconfig.encode(), f'cat > {state}/ssh.conf')
    ssh = ["ssh", "-F", "/dev/null", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
           "-o", "UserKnownHostsFile=" + server.config["known_hosts"], "-o", "ExitOnForwardFailure=yes",
           "-i", server.config["ssh_key"], "-p", str(sv["port"]), "-N", "-R",
           f'127.0.0.1:{port}:127.0.0.1:{cv["port"]}', "tester@127.0.0.1"]
    tunnel = None if guest_gateway else subprocess.Popen(ssh)
    try:
        for _ in range(0 if guest_gateway else 16):
            if tunnel.poll() is not None:
                raise RuntimeError("SSH forwarding failed")
            if server.ssh(sv, f"ss -ltn | grep -F '127.0.0.1:{port} '", check=False).returncode == 0:
                break
            time.sleep(1)
        result = json.loads(call(server, sv, f'cd {state}; python3 -m sg00.controller --state id '
                                 '--ssh-config ssh.conf --known-hosts hosts --agent-public agent.json'))
        if result.get("status") != "success":
            raise RuntimeError("Agent returned an unsuccessful signed result")
        report.write_text(json.dumps(dict(controller=sv["name"], agent=name, signed_exchange=True,
                                          response_fields=sorted(result)), indent=2))
    finally:
        if tunnel is not None:
            tunnel.terminate()
            tunnel.wait(timeout=10)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("controller", "desktop"):
        p.add_argument(k, type=Path)
    p.add_argument("port", type=int)
    p.add_argument("report", type=Path)
    p.add_argument("--guest-gateway", action="store_true")
    a = p.parse_args()
    run(a.controller, a.desktop, a.port, a.report, guest_gateway=a.guest_gateway)
