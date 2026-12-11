"""Export verified public receipts from the isolated qualification VM."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from manage import Lab

VERIFY = """
import json, subprocess
from pathlib import Path
d=Path.home()/'bench-transactions'
records={}
for p in sorted(d.glob('SG-*.json')):
    if not p.name.endswith('-intent.json'):
        subprocess.run(['/opt/server-guardian-hardlinks/sg-controls','verify',str(p),
                        '--pin',str(d/'pin.json'),'--controller',str(d/'controller/identity.json')],
                       stdout=subprocess.DEVNULL,check=True)
    records[p.name]=json.loads(p.read_text())
records['broker-public.json']=json.loads((d/'pin.json').read_text())
records['controller-public.json']=json.loads((d/'controller/identity.json').read_text())
print(json.dumps(records))
"""


def export(config, report):
    import shlex
    lab = Lab(config)
    vm, = lab.config["vms"]
    response = lab.ssh(vm, "python3 -c " + shlex.quote(VERIFY), timeout=420)
    records = json.loads(response.stdout)
    intents = [v for k, v in records.items() if k.endswith("-intent.json")]
    catalog = json.loads(lab.ssh(vm, "/opt/server-guardian-hardlinks/sg-controls catalog").stdout)
    if {r["control"] for r in intents} != {c["control_id"] for c in catalog}:
        raise RuntimeError("Catalog coverage incomplete")
    for r in intents:
        for phase, expected in (("status", r["before"]), ("rebooted", r["desired"]), ("restored", r["before"])):
            if records[r["control"]+"-"+phase+".json"]["result"]["value_after"] != expected:
                raise RuntimeError("Control state mismatch")
        if r["before"] != r["desired"]:
            for phase in ("apply", "rollback"):
                if r["control"]+"-"+phase+".json" not in records:
                    raise RuntimeError("Signed action receipt missing")
    with ZipFile(report, "w", ZIP_DEFLATED) as archive:
        for name, value in records.items():
            archive.writestr(name, json.dumps(value, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    export(args.config, args.report)
