"""Check multi-server receipt boundaries with signed VM laboratory evidence."""
import json
from pathlib import Path

import pytest

from p2_signed_policy import Denied
from sg_hardlinks import verify_receipt

EVIDENCE = Path(__file__).resolve().parents[1] / "hardening" / "evidencias"


def document(name):
    return json.loads((EVIDENCE / name).read_text())


@pytest.mark.parametrize("server", ["ubuntu", "debian", "noble"])
def test_receipt_matches_its_enrolled_server(server):
    result = verify_receipt(
        document(f"{server}-apply.json"),
        document(f"{server}-pin.json"),
        document("controller-public.json"),
    )
    assert result["value_after"] == 1


@pytest.mark.parametrize("other", ["debian", "noble"])
def test_controller_rejects_receipt_from_another_vm(other):
    with pytest.raises(Denied, match="Invalid broker receipt"):
        verify_receipt(
            document(f"{other}-apply.json"),
            document("ubuntu-pin.json"),
            document("controller-public.json"),
        )


def test_controller_rejects_previous_valid_transaction_for_new_request():
    current_request = document("ubuntu-api-apply.json")["request"]
    with pytest.raises(Denied, match="Invalid broker receipt"):
        verify_receipt(
            document("ubuntu-apply.json"),
            document("ubuntu-pin.json"),
            document("controller-public.json"),
            expected=current_request,
        )


def test_changing_vm_id_cannot_redirect_a_signed_receipt():
    receipt = document("debian-apply.json")
    pin = document("ubuntu-pin.json")
    receipt["request"]["server_id"] = pin["server_id"]
    with pytest.raises(Denied, match="Invalid broker receipt"):
        verify_receipt(receipt, pin, document("controller-public.json"))
