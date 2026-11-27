"""Lab remediation must refuse foreign edits before running privileged commands."""

import hashlib
import json
import pytest
from lab import scap_block_trial as base
from lab import scap_access_block_trial as access


def journal(path):
    return dict(
        files=[
            dict(
                path=str(path),
                before=None,
                before_meta=None,
                after=hashlib.sha256(path.read_bytes()).hexdigest(),
                after_meta=base.metadata(path),
            )
        ]
    )


@pytest.mark.parametrize("change", ["content", "mode", "symlink"])
def test_verification_refuses_foreign_edits(tmp_path, monkeypatch, change):
    p = tmp_path / "policy"
    p.write_text("owned")
    j = journal(p)

    def forbidden(*args):
        raise AssertionError("Privileged command reached after drift")

    monkeypatch.setattr(base, "run", forbidden)
    if change == "content":
        p.write_text("external")
    elif change == "mode":
        p.chmod(0o400)
    else:
        other = tmp_path / "other"
        p.rename(other)
        p.symlink_to(other)
    with pytest.raises(ValueError):
        base.verify(j)


def test_rollback_refuses_edit_before_any_restore(tmp_path, monkeypatch):
    p = tmp_path / "policy"
    p.write_text("owned")
    j = journal(p)
    p.write_text("external")
    monkeypatch.setattr(
        base, "run", lambda *args: pytest.fail("No command after drift")
    )
    with pytest.raises(ValueError, match="External"):
        base.rollback(j)
    assert p.read_text() == "external"


def test_firewall_normalization_keeps_security_semantics(monkeypatch):
    body = {
        "nftables": [
            {"metainfo": {"version": "x"}},
            {"rule": {"handle": 5, "expr": [{"accept": None}]}},
        ]
    }
    monkeypatch.setattr(access, "run", lambda *args: json.dumps(body))
    a = access.nft_state()
    body["nftables"][1]["rule"]["handle"] = 9
    assert access.nft_state() == a
    body["nftables"][1]["rule"]["expr"] = [{"drop": None}]
    assert access.nft_state() != a


def test_log_rollback_preserves_new_events(tmp_path, monkeypatch):
    from lab import scap_log_modes_trial as logs

    folder = tmp_path / "logs"
    folder.mkdir()
    state = tmp_path / "state"
    state.mkdir(mode=0o700)
    p = folder / "application.log"
    p.write_text("before\n")
    p.chmod(0o644)
    monkeypatch.setattr(logs, "ROOT", folder)
    monkeypatch.setattr(logs, "STATE", state)
    logs.apply()
    assert p.stat().st_mode & 0o777 == 0o640
    with p.open("a") as stream:
        stream.write("after-hardening\n")
    j = json.loads((state / "journal.json").read_text())
    logs.rollback(j)
    assert p.read_text() == "before\nafter-hardening\n"
    assert p.stat().st_mode & 0o777 == 0o644


def test_preexisting_shm_protection_is_not_downgraded():
    base.require_shm_baseline("rw,nodev,nosuid,inode64")
    with pytest.raises(ValueError, match="preexisting"):
        base.require_shm_baseline("rw,nodev,nosuid,noexec,inode64")


def test_service_account_uid_drift_is_not_overwritten(monkeypatch):
    from lab import scap_service_shell_trial as service

    before = dict(
        name="postgres",
        uid=104,
        gid=104,
        home="/var/lib/postgresql",
        gecos="",
        shell="/bin/bash",
    )
    monkeypatch.setattr(service, "account", lambda: dict(before, uid=999))
    monkeypatch.setattr(
        service.subprocess,
        "run",
        lambda *a, **kw: pytest.fail("No usermod after UID drift"),
    )
    with pytest.raises(ValueError, match="Foreign"):
        service.rollback(dict(before=before))
