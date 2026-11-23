import base64
import json

from control_entitlement import evaluate
from modules.module_08.tests.test_controller_adapter import artifacts, _INSTALL, _NOW


def test_paid_gate_reuses_sg08_and_limits(artifacts):
    license_doc, activation, revocation, keys=artifacts
    config=dict(license=json.loads(license_doc), activation=json.loads(activation),
                revocation=json.loads(revocation), installation_id=_INSTALL,
                trusted_keys={k:base64.b64encode(v).decode() for k,v in keys.items()})
    assert evaluate(config,"server-a",["server-a"],now=_NOW).commercially_eligible
    assert not evaluate(config,"server-c",["server-a","server-b"],now=_NOW).commercially_eligible
    config["license"]["signature"]="A"*86
    assert not evaluate(config,"server-a",["server-a"],now=_NOW).commercially_eligible
