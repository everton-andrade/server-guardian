import json, subprocess, shutil, hashlib, sys
from pathlib import Path
import argparse

parser = argparse.ArgumentParser(
    description="Fresh local namespaces; no SSH, VM or reboot certification"
)
parser.add_argument("--source", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
source = args.source.resolve()
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=False)
agent = out / "agent"
controller = out / "controller"
exe = sys.executable


def install(src, prefix, role):
    r = subprocess.run(
        [
            exe,
            str(root / "guardian-install.py"),
            "--prefix",
            str(prefix),
            "install",
            "--source",
            str(src),
            "--role",
            role,
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(r.stdout)


install(source, controller, "controller")
install(source, agent, "agent")
py = controller / "current/venv/bin/python"
ap = agent / "current/venv/bin/python"
cstate = controller / "state"
astate = agent / "state"
subprocess.run(
    [str(py), "-m", "sg00.provision", "controller-init", "--state", str(cstate)],
    check=True,
    capture_output=True,
)
subprocess.run(
    [
        str(ap),
        "-m",
        "sg00.provision",
        "agent-init",
        "--state",
        str(astate),
        "--controller-public",
        str(cstate / "identity.json"),
    ],
    check=True,
    capture_output=True,
)
script = """import sys,subprocess,json
from pathlib import Path
from sg00.identity import read_public
from sg00.security import request_new,verify_response
from server_guardian_core.canonical import canonical_json
controller,agent,python=map(Path,sys.argv[1:])
public=read_public(agent/'identity.json','agent')
r=request_new(controller,public)
p=subprocess.run([str(python),'-m','sg00.agent','--state',str(agent)],input=canonical_json(r),capture_output=True,check=True)
assert verify_response(p.stdout.strip(),r,public)['status']=='success'
print('Signed audit and evidence verified')
"""


def audit():
    return subprocess.check_output(
        [str(py), "-c", script, str(cstate), str(astate), str(ap)], text=True
    ).strip()


print(audit(), flush=True)


def statehash():
    return {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for state in [astate, cstate]
        for p in state.rglob("*")
        if p.is_file()
    }


before = statehash()
second = out / "upgrade-source"
shutil.copytree(source, second)
p = second / "README.md"
p.write_text(p.read_text() + "\nAcceptance artifact B (same code/state contract).\n")
m = json.loads((second / "release-manifest.json").read_text())
m["files"]["README.md"] = hashlib.sha256(p.read_bytes()).hexdigest()
(second / "release-manifest.json").write_text(json.dumps(m))
for prefix, role in [(controller, "controller"), (agent, "agent")]:
    print(install(second, prefix, role), flush=True)
assert before == statehash()
print(audit(), flush=True)
for prefix in [controller, agent]:
    subprocess.run(
        [exe, str(root / "guardian-install.py"), "--prefix", str(prefix), "rollback"],
        check=True,
        capture_output=True,
    )
print(audit(), flush=True)
print(
    "PASS fresh namespaces, two roles, artifact upgrade, exact state preservation, rollback, signed audits. SSH/VM/reboot not exercised.",
    flush=True,
)
