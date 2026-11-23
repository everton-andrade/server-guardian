"""Untrusted contributions remain declarations and cannot select arbitrary execution."""
import json
import pytest
from contribute_control import review
from control_catalog import Catalog


@pytest.mark.parametrize("update", [
    {"parameter": "kernel.dmesg_restrict; touch /tmp/sg-untrusted"},
    {"resource": "../../etc/shadow"},
    {"version": "1.0.0;id"},
    {"desired": True},
    {"command": ["sh", "-c", "id"]},
    {"requires_backup": False},
    {"reversible": False},
    {"scope": "shell"},
])
def test_external_contribution_cannot_escape_executor_contract(update):
    catalog = Catalog()
    declaration = dict(catalog.lookup("SG-03-DMESG").declaration, **update)
    with pytest.raises(ValueError):
        review(declaration, catalog)


def test_duplicate_contribution_field_cannot_override_safe_parameter(tmp_path):
    body = Catalog().lookup("SG-03-DMESG").declaration
    encoded = json.dumps(body)
    payload = encoded[:-1] + ',"parameter":"kernel.hostname"}'
    target = tmp_path / "SG-03-DMESG.json"
    target.write_text(payload)
    with pytest.raises(ValueError):
        Catalog(tmp_path)
