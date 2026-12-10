"""Executar apenas na VM descartável inscrita, com o usuário tester."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

folder = Path.home() / "bench-transactions"
base = Path("/opt/server-guardian-hardlinks")
cli = str(base / "sg-controls")
state = folder / "controller"
pin = folder / "pin.json"


def command(*args):
    return subprocess.check_output([str(arg) for arg in args], text=True)


def receipt(action, control, record, plan, expected=None, label=None):
    args = [cli, "run", action, control, record["tx"], "--state", state, "--pin", pin, "--plan-hash", plan]
    if expected is not None:
        args += ["--expected", str(expected)]
    if action != "status":
        args += ["--confirm"]
    path = folder / (control + "-" + (label or action) + ".json")
    path.write_text(command(*args))
    command(cli, "verify", path, "--pin", pin, "--controller", state / "identity.json")
    return json.loads(path.read_text())["result"]["value_after"]


def apply():
    folder.mkdir(mode=0o700)
    command(base / "sg-hardlinks", "init", state)
    pin.write_text(command("sudo", cli, "enroll", state / "identity.json"))
    for control in json.loads(command(cli, "catalog")):
        name, wanted = control["control_id"], control["desired"]
        record = dict(tx=str(uuid4()), control=name, desired=wanted)
        before = receipt("status", name, record, "0"*64)
        if type(before) is not int:
            raise ValueError("Leitura inválida " + name)
        record["before"] = before
        plan = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()
        record["plan"] = plan
        path = folder / (name + "-intent.json")
        path.write_text(json.dumps(record))
        if wanted == before:
            print(name, before, "já conforme", flush=True)
            continue
        after = receipt("apply", name, record, plan, before)
        if after != wanted:
            raise ValueError("Aplicação divergente " + name)
        print(name, before, after, "recibo verificado", flush=True)


def rollback():
    for path in sorted(folder.glob("*-intent.json"), reverse=True):
        r = json.loads(path.read_text())
        if r["before"] != r["desired"]:
            value = receipt("rollback", r["control"], r, r["plan"], r["before"])
            print(r["control"], "rollback", value, flush=True)


def verify_phase(label):
    for path in sorted(folder.glob("*-intent.json")):
        r = json.loads(path.read_text())
        expected = r["desired"] if label == "rebooted" else r["before"]
        value = receipt("status", r["control"], r, r["plan"], r["before"], label)
        result = json.loads((folder / (r["control"] + "-" + label + ".json")).read_text())["result"]
        if value != expected or (r["before"] != r["desired"] and
                                  result["phase"] != {"rebooted": "applied", "restored": "restored"}[label]):
            raise ValueError("Estado divergente " + r["control"])
        print(r["control"], label, value, flush=True)


if __name__ == "__main__":
    {"apply": apply, "rollback": rollback, "rebooted": lambda: verify_phase("rebooted"),
     "restored": lambda: verify_phase("restored")}[sys.argv[1]]()
