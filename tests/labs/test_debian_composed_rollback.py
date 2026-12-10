"""O journal intermediário só pode ser reconciliado com uma criação comprovada."""
import base64
import hashlib
import json

import pytest

from companies.labs.sectors.validation.debian13 import restauracao


@pytest.mark.parametrize("condition", ["restored", "tampered", "remaining", "symlink"])
def test_composed_rollback_requires_matching_digest_and_absence(tmp_path, monkeypatch, condition):
    target = tmp_path / "dropin.conf"
    contents = b"PermitRootLogin no\n"
    step = {"step": "acesso-firewall", "status": "restored"}
    item = {"path": str(target), "before": hashlib.sha256(contents).hexdigest(), "before_meta": {"mode": 420}}
    files = {
        "/var/lib/guardian-labs-campanha/etapas.json": [step, {"step": "SSH-7408", "status": "restored"}],
        "/var/lib/sg-scap-access/journal.json": {"phase": "restored", "files": [item]},
        "/var/lib/sg-ubuntu-profile-trial/SSH-7408.json": [
            {"path": str(target), "exists": False, "after": base64.b64encode(contents).decode()}
        ],
    }
    if condition == "tampered":
        item["before"] = "0"*64
    elif condition == "remaining":
        target.write_bytes(contents)
    elif condition == "symlink":
        target.symlink_to(tmp_path / "absent")
    monkeypatch.setattr(restauracao, "read", lambda path: json.loads(json.dumps(files[path])))
    verified = []
    if condition == "restored":
        restauracao.main(verified.append)
        assert verified[0]["files"][0]["before"] is None
        assert item["before"] == hashlib.sha256(contents).hexdigest()
    else:
        with pytest.raises(ValueError, match="Inconsistência"):
            restauracao.main(verified.append)
        assert not verified
