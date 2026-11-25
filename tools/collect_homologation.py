"""Build reviewable per-control evidence files from a completed maintained lab run."""
import argparse
import json
from pathlib import Path

from control_catalog import Catalog
from control_broker import verify_receipt


def collect(run, output, directory=Path(__file__).resolve().parents[1]/"controls", control_ids=None):
    records=json.loads(Path(run).read_text())
    trusted=json.loads((directory/"homologation/trusted-lab.json").read_text())
    catalog = Catalog(directory)
    selected = [catalog.lookup(cid) for cid in control_ids] if control_ids else catalog.controls
    output.mkdir(mode=0o700,parents=True,exist_ok=False)
    for control in selected:
        machines=[]
        for record in records:
            if record["control"] != control.declaration:
                continue
            pin=trusted["brokers"][record["machine"]]
            applied,repeated,recovery=record["applied"],record["repeated"],record["recovery"]
            for signed in (applied,repeated,recovery):
                verify_receipt(signed,pin,trusted["controller"])
            machines.append(dict(name=record["machine"],platform=applied["result"]["platform"],
                                 applied=applied,repeated=repeated,local_recovery=recovery,pin=pin))
        if not machines:
            raise ValueError("No maintained VM evidence for "+control.id)
        body=dict(schema="sg.control-homologation.v1",control_id=control.id,
                  version=control.declaration["version"],control_sha256=control.hash,
                  controller_public=trusted["controller"],machines=machines)
        (output/(control.id+"-"+control.declaration["version"]+".json")).write_text(
            json.dumps(body,ensure_ascii=False,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--control",action="append")
    args=parser.parse_args()
    collect(args.run,args.output,control_ids=args.control)
