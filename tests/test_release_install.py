import json
from unittest.mock import patch
import pytest
from tools.release_install import Installer, atomic, validate, SCHEMA


def release(inst, name):
    p = inst.prefix / "releases" / name
    p.mkdir(parents=True)
    atomic(p / "release.json", dict(state_contract=SCHEMA))
    return p


def test_interruption_after_switch_restores_previous_without_touching_state(tmp_path):
    inst = Installer(tmp_path / "prefix")
    release(inst, "a")
    release(inst, "b")
    inst.activate("a", "agent")
    state = inst.prefix / "state"
    state.mkdir()
    (state / "private.key").write_bytes(b"identity")
    old = json.loads(inst.active.read_text())
    atomic(inst.pending, dict(old=old, new={"release": "b"}))
    inst.switch("b")
    assert inst.recover()["status"] == "recovered_previous_activation"
    assert (inst.prefix / "current").resolve().name == "a"
    assert (state / "private.key").read_bytes() == b"identity"
    assert json.loads(inst.active.read_text()) == old


def test_first_install_interruption_removes_only_activation(tmp_path):
    inst = Installer(tmp_path / "prefix")
    release(inst, "a")
    atomic(inst.pending, dict(old=None, new={"release": "a"}))
    inst.switch("a")
    inst.recover()
    assert not (inst.prefix / "current").exists()
    assert (inst.prefix / "releases/a").exists()


def test_rollback_preserves_state_and_refuses_schema_mismatch(tmp_path):
    inst = Installer(tmp_path / "prefix")
    release(inst, "a")
    release(inst, "b")
    inst.activate("a", "controller")
    inst.activate("b", "controller")
    with patch.object(inst, "health"):
        inst.rollback()
    assert (inst.prefix / "current").resolve().name == "a"
    atomic(inst.prefix / "releases/b/release.json", dict(state_contract="unknown"))
    with pytest.raises(ValueError):
        inst.rollback()


def test_integrity_and_path_escape_rejected(tmp_path):
    (tmp_path / "file").write_text("content")
    with pytest.raises(ValueError):
        validate(
            tmp_path,
            dict(schema_version=1, state_contract=SCHEMA, files={"file": "bad"}),
        )
    with pytest.raises(ValueError):
        validate(
            tmp_path,
            dict(schema_version=1, state_contract=SCHEMA, files={"../outside": "bad"}),
        )


def test_role_change_and_pending_update_refused(tmp_path):
    inst = Installer(tmp_path / "prefix")
    release(inst, "a")
    inst.activate("a", "agent")
    with pytest.raises(ValueError):
        inst.activate("a", "controller")
    atomic(inst.pending, {"old": None})
    with pytest.raises(ValueError):
        inst.activate("a", "agent")
