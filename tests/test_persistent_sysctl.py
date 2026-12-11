import json
import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest
from control_catalog import Catalog
from persistent_sysctl import Configuration, PersistentTransactions
from sysctl_engine import Transactions
from p2_signed_policy import Denied


class Memory:
    def __init__(self, value):
        self.value = value

    def read(self):
        return self.value

    def write(self, value):
        self.value = value


@pytest.fixture
def setup(tmp_path):
    control = Catalog().lookup("SG-03-KPTR")
    (tmp_path / "etc/sysctl.d").mkdir(mode=0o755, parents=True)
    config = Configuration(control, tmp_path, False)
    db = sqlite3.connect(tmp_path / "journal")
    engine = PersistentTransactions(Transactions(db))
    yield control, config, engine, Memory(1)
    db.close()


def test_persistence_reboot_and_recovery(setup):
    c, f, e, io = setup
    tx = str(uuid4())
    binding = c.binding("a" * 64, 1)
    e.execute(c, tx, binding, "apply", "boot1", io, 1, f)
    assert f.read()["body"] == f.body
    assert e.execute(c, tx, binding, "status", "boot2", io, config=f)["persistence"][
        "verified_after_reboot"
    ]
    r = e.execute(c, tx, binding, "rollback", "boot2", io, config=f)
    assert r["persistence"]["reboot_required"] and io.value == 2 and f.read() is None
    io.value = 1
    r = e.execute(c, tx, binding, "status", "boot3", io, config=f)
    assert (
        r["phase"] == "restored"
        and r["persistence"]["restoration_verified_after_reboot"]
    )
    assert (
        e.execute(c, tx, binding, "rollback", "boot3", io, config=f)["phase"]
        == "restored"
    )


def test_conflict_and_external_file_change(setup):
    c, f, e, io = setup
    path = f.directory / "zzzzz-operator.conf"
    path.write_text(c.parameter + "=0\n")
    with pytest.raises(Denied, match="conflicts"):
        e.execute(c, str(uuid4()), "b", "apply", "boot", io, 1, f)
    assert io.value == 1 and f.read() is None
    path.unlink()
    tx = str(uuid4())
    e.execute(c, tx, "b", "apply", "boot", io, 1, f)
    f.path.write_text("operator edit\n")
    with pytest.raises(Denied, match="External"):
        e.execute(c, tx, "b", "rollback", "boot", io, config=f)
    assert f.path.read_text() == "operator edit\n"


def test_backup_mode_and_same_boot_rollback(setup):
    c, f, e, io = setup
    f.path.write_text("# previous\n" + c.parameter + "=1\n")
    f.path.chmod(0o600)
    original = f.read()
    tx = str(uuid4())
    e.execute(c, tx, "b", "status", "boot", io, config=f)
    e.execute(c, tx, "b", "apply", "boot", io, 1, f)
    assert (
        e.execute(c, tx, "b", "rollback", "boot", io, config=f)["phase"] == "restored"
    )
    assert f.read() == original and io.value == 1


@pytest.mark.parametrize("stage", ["file", "kernel"])
def test_crash_after_durable_backup_can_restore(setup, stage):
    c, f, e, io = setup
    tx = str(uuid4())
    replace = f.replace
    write = io.write
    if stage == "file":

        def fail(snapshot):
            replace(snapshot)
            raise OSError("crash after file commit")

        f.replace = fail
    else:

        def fail(value):
            write(value)
            raise OSError("crash after kernel write")

        io.write = fail
    with pytest.raises(OSError):
        e.execute(c, tx, "b", "apply", "boot", io, 1, f)
    f.replace = replace
    io.write = write
    assert (
        e.execute(c, tx, "b", "rollback", "boot", io, config=f)["phase"] == "restored"
    )
    assert f.read() is None and io.value == 1


def test_later_bad_configuration_does_not_block_local_recovery(setup):
    c, f, e, io = setup
    tx = str(uuid4())
    e.execute(c, tx, "b", "apply", "boot", io, 1, f)
    (f.directory / "zzzzz-unresolved.conf").write_text("unknown syntax\n")
    result = e.execute(c, tx, "b", "rollback", "boot", io, config=f)
    assert (
        result["phase"] == "restored"
        and result["persistence"]["conflicts"][0]["blocking"]
    )


def test_foreign_runtime_owner_and_second_owner_after_reboot_are_denied(setup):
    c, f, e, io = setup
    tx = str(uuid4())
    e.execute(c, tx, "b", "apply", "boot1", io, 1, f)
    with pytest.raises(Denied, match="owned"):
        e.execute(c, str(uuid4()), "b", "apply", "boot2", io, 2, f)
    runtime = dict(c.declaration, scope="runtime")
    from control_catalog import load

    with pytest.raises(Denied, match="owned"):
        e.txs.execute(
            load(runtime), str(uuid4()), "b", "apply", "boot2", io, expected=2
        )


def test_bad_boot_state_never_reports_persistence_verified(setup):
    c, f, e, io = setup
    tx = str(uuid4())
    e.execute(c, tx, "b", "apply", "boot1", io, 1, f)
    io.value = 0
    result = e.execute(c, tx, "b", "status", "boot2", io, config=f)
    assert not result["persistence"]["verified_after_reboot"]
    assert io.value == 0


def test_corrupt_backup_never_reaches_kernel(setup):
    c, f, e, io = setup
    tx = str(uuid4())
    e.execute(c, tx, "b", "apply", "boot", io, 1, f)
    e.db.execute("UPDATE control_changes SET original=? WHERE id=?", ("1\n0", tx))
    e.db.commit()
    with pytest.raises(Denied, match="Invalid persistent backup"):
        e.execute(c, tx, "b", "rollback", "boot", io, config=f)
    assert io.value == 2


@pytest.mark.parametrize("control_id", [c.id for c in Catalog().controls])
def test_shared_persistence_lifecycle_for_each_control(tmp_path, control_id):
    c = Catalog().lookup(control_id)
    (tmp_path / "etc/sysctl.d").mkdir(mode=0o755, parents=True)
    f = Configuration(c, tmp_path, False)
    with sqlite3.connect(":memory:") as db:
        e = PersistentTransactions(Transactions(db))
        initial = 0 if c.desired else 1
        io = Memory(initial)
        tx = str(uuid4())
        e.execute(c, tx, "binding", "apply", "first", io, initial, f)
        assert io.value == c.desired
        assert e.execute(c, tx, "binding", "status", "second", io, config=f)[
            "persistence"
        ]["verified_after_reboot"]
        assert e.execute(c, tx, "binding", "rollback", "second", io, config=f)[
            "persistence"
        ]["reboot_required"]
        io.value = initial
        assert (
            e.execute(c, tx, "binding", "status", "third", io, config=f)["phase"]
            == "restored"
        )


@pytest.mark.parametrize(
    "backup",
    [
        {"body": "x", "mode": 0o777},
        {"body": "x", "mode": 0o4644},
        {"body": 3, "mode": 0o600},
        [],
    ],
)
def test_corrupt_file_backup_is_not_written(setup, backup):
    c, f, e, io = setup
    tx = str(uuid4())
    e.execute(c, tx, "b", "apply", "boot", io, 1, f)
    installed = f.read()
    e.db.execute(
        "UPDATE persistent_files SET original=? WHERE id=?", (json.dumps(backup), tx)
    )
    e.db.commit()
    with pytest.raises(Denied, match="Invalid persistent file backup"):
        e.execute(c, tx, "b", "rollback", "boot", io, config=f)
    assert f.read() == installed and io.value == 2


def test_file_change_after_plan_is_preserved_even_if_runtime_matches(setup):
    c, f, e, io = setup
    tx = str(uuid4())
    e.execute(c, tx, "initial", "status", "boot", io, config=f)
    f.path.write_text("# operator change\n")
    with pytest.raises(Denied, match="changed after initial observation"):
        e.execute(c, tx, "approved", "apply", "boot", io, 1, f)
    assert f.path.read_text() == "# operator change\n" and io.value == 1


def test_startup_reapplies_owned_policy_and_refuses_foreign_file(
    setup, tmp_path, monkeypatch
):
    import persistent_boot
    import control_broker
    from contextlib import contextmanager
    from p2_execution_receipts import initialize_key, public_identity, _signed_document

    c, f, e, io = setup
    tx = str(uuid4())
    e.execute(c, tx, "b", "apply", "boot", io, 1, f)
    state = tmp_path / "signing"
    state.mkdir(mode=0o700)
    initialize_key(state, require_root=False)
    pin = dict(public_identity(state, require_root=False), server_id=str(uuid4()))

    @contextmanager
    def locked(_):
        yield e.txs

    monkeypatch.setattr(control_broker, "locked", locked)
    monkeypatch.setattr(persistent_boot.os, "geteuid", lambda: 0)
    monkeypatch.setattr(
        persistent_boot, "_policy", lambda *a, **k: {"server_id": pin["server_id"]}
    )
    monkeypatch.setattr(
        persistent_boot,
        "_signed_document",
        lambda root, document, **kw: _signed_document(
            root, document, require_root=False
        ),
    )
    monkeypatch.setattr(persistent_boot, "Configuration", lambda control: f)
    monkeypatch.setattr(persistent_boot, "Sysctl", lambda parameter: io)
    io.value = 0
    good = persistent_boot.enforce(state)
    assert not good["failed"] and io.value == c.desired
    control_broker.verify_receipt(good["records"][0], pin)
    with pytest.raises(Denied, match="current request"):
        control_broker.verify_receipt(
            good["records"][0], pin, expected={"operation": "status"}
        )
    f.path.write_text("changed by operator\n")
    io.value = 0
    failed = persistent_boot.enforce(state)
    assert (
        failed["failed"]
        and io.value == 0
        and f.path.read_text() == "changed by operator\n"
    )
    control_broker.verify_receipt(failed["records"][0], pin)


def test_extended_attributes_are_not_silently_lost(setup):
    import os

    c, f, e, io = setup
    f.path.write_text("previous configuration\n")
    try:
        os.setxattr(f.path, "user.guardian-test", b"preserve")
    except OSError:
        pytest.skip("Filesystem does not support user attributes")
    with pytest.raises(Denied, match="Extended attributes"):
        e.execute(c, str(uuid4()), "b", "apply", "boot", io, 1, f)
    assert os.getxattr(f.path, "user.guardian-test") == b"preserve"
    assert f.path.read_text() == "previous configuration\n" and io.value == 1
