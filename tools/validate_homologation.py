"""Verify version coverage and broker-attested acceptance using pinned lab identities."""
import json
from pathlib import Path

from control_catalog import Catalog
from control_broker import verify_receipt


def validate(directory=Path(__file__).resolve().parents[1]/"controls"):
    catalog = Catalog(directory)
    evidence = directory/"homologation"
    trusted = json.loads((evidence/"trusted-lab.json").read_text())
    for control in catalog.controls:
        record = json.loads((evidence/(control.id+"-"+control.declaration["version"]+".json")).read_text())
        if (record["control_sha256"] != control.hash or record["control_id"] != control.id
                or record["version"] != control.declaration["version"]):
            raise ValueError("Acceptance evidence is for a different declaration")
        coverage = set()
        for machine in record["machines"]:
            pin = trusted["brokers"][machine["name"]]
            receipt, recovery = machine["applied"], machine["local_recovery"]
            repeated = machine["repeated"]
            repeat_result = verify_receipt(repeated,pin,trusted["controller"])
            result = verify_receipt(receipt,pin,trusted["controller"])
            restored = verify_receipt(recovery,pin)
            if (receipt["request"]["operation"] != "apply" or repeated["request"]["operation"] != "apply"
                    or repeated["control"] != control.declaration
                    or recovery["legacy"] or recovery["control"] != control.declaration
                    or receipt["control"] != control.declaration or result["phase"] != "applied"
                    or result["value_before"] == control.desired
                    or result["value_after"] != control.desired
                    or restored["value_after"] != result["value_before"]
                    or recovery["transaction_id"] != receipt["request"]["execution_id"]
                    or repeated["request"]["execution_id"] != receipt["request"]["execution_id"]
                    or repeated["request"]["request_id"] == receipt["request"]["request_id"]
                    or repeat_result["value_before"] != control.desired
                    or repeat_result["value_after"] != control.desired):
                raise ValueError("Acceptance did not prove an actual change and restoration")
            coverage.add((result["platform"]["ID"], result["platform"]["VERSION_ID"]))
        required = {(os,version) for os,versions in control.declaration["supported_versions"].items()
                    for version in versions}
        if not required <= coverage:
            raise ValueError("Missing real-VM coverage: "+str(required-coverage))
        print(control.id,control.declaration["version"],"PASS verified VM coverage")


if __name__=="__main__":
    validate()
