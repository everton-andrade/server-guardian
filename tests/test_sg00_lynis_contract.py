from pathlib import Path
import sys
import tempfile
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from sg00_lynis_contract import ContractError, parse_intent
from sg00_lynis_inspection import CommandObservation, inspect_lynis, os_release


def intent(operation="audit.lynis.inspect", consent=False):
    return {
        "schema": 1, "operation": operation,
        "request_id": str(uuid4()), "server_id": str(uuid4()),
        "controller_id": str(uuid4()), "approved_install": consent,
    }


def test_inspect_intent():
    assert parse_intent(intent()).operation.value == "audit.lynis.inspect"


def test_install_requires_explicit_consent():
    with pytest.raises(ContractError):
        parse_intent(intent("package.install.lynis"))
    assert parse_intent(intent("package.install.lynis", True)).approved_install


def test_audit_rejects_unexpected_consent():
    with pytest.raises(ContractError):
        parse_intent(intent("audit.lynis.run", True))


@pytest.mark.parametrize("field,value", [
    ("schema", True), ("operation", "shell.execute"),
    ("approved_install", 1), ("request_id", "INVALID"),
    ("server_id", "123"),
])
def test_invalid_inputs(field, value):
    data = intent()
    data[field] = value
    with pytest.raises(ContractError):
        parse_intent(data)


def test_unknown_key_rejected():
    data = intent()
    data["command"] = "sudo apt install lynis"
    with pytest.raises(ContractError):
        parse_intent(data)


def test_os_release_parsing():
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "os-release"
        path.write_text('ID="ubuntu"\nVERSION_ID="22.04"\n')
        assert os_release(path) == {"distribution": "ubuntu", "version": "22.04"}
        path.write_text('ID=arch\nVERSION_ID=2026\n')
        with pytest.raises(ValueError):
            os_release(path)


def test_inspection_never_approves_installation():
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "os-release"
        path.write_text('ID=ubuntu\nVERSION_ID=22.04\n')
        def runner(argv, timeout):
            assert timeout <= 12
            if argv[0].endswith("dpkg-query"):
                return CommandObservation(0, "install ok installed\n3.0.9\n", "", False, None)
            assert argv == ["/usr/sbin/lynis", "show", "version"]
            return CommandObservation(0, "3.0.9\n", "", False, None)
        result = inspect_lynis(runner, path)
        assert result["installed"] and result["functional"]
        assert not result["origin_verified"]
        assert not result["installation_allowed"]


def test_missing_lynis_does_not_execute():
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "os-release"
        path.write_text('ID=debian\nVERSION_ID=12\n')
        calls = []
        def runner(argv, timeout):
            calls.append(argv)
            return CommandObservation(1, "", "not installed", False, None)
        result = inspect_lynis(runner, path)
        assert not result["functional"]
        assert len(calls) == 1
