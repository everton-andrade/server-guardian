"""Control contribution and durable recovery regression cases."""
import copy
import json
import sqlite3
from pathlib import Path
from uuid import uuid4

import pytest

from control_catalog import Catalog, load
from control_broker import DOMAIN, request_new, verify_receipt, parse_binding
from p2_execution_receipts import initialize_key, public_identity, _signed_document
from p2_signed_policy import Denied
from sg00.identity import identity_create
from sg00_sysctl_policy import _check_signature
from sysctl_engine import Transactions

@pytest.fixture(params=[c.id for c in Catalog().controls])
def control(request):
    return Catalog().lookup(request.param)


@pytest.mark.parametrize("patch", [
    {"desired":True}, {"parameter":"../../etc/shadow"}, {"scope":"unsupported"},
    {"family":"shell"}, {"editions":["anything"]}, {"version":"latest"},
    {"reversible":False}, {"requires_backup":False}, {"extra":"ignored"},
])
def test_contribution_rejects_unsupported_fields(control, patch):
    with pytest.raises(ValueError):
        load(dict(control.declaration, **patch))


def test_wire_binding_and_receipt_tamper(tmp_path, control):
    state = tmp_path/"controller"
    public = identity_create(state, "controller")
    broker = tmp_path/"broker"
    broker.mkdir(mode=0o700)
    initialize_key(broker, require_root=False)
    pin = dict(public_identity(broker, require_root=False), server_id=str(uuid4()))
    req = request_new(state, pin, control, str(uuid4()), "apply", "a"*64, 0)
    _check_signature(req, public["public_key"], DOMAIN)
    assert parse_binding(req["parameter"])[-1] == "0"
    signed = _signed_document(broker, dict(schema="sg.controls.receipt.v1", request=req,
                              control=control.declaration, result={"value_after":control.desired,"persistence":{"file_matches":True}}), require_root=False)
    assert verify_receipt(signed, pin, public, req)["value_after"] == control.desired
    tampered = copy.deepcopy(signed)
    tampered["control"]["desired"] = 0 if control.desired != 0 else 1
    with pytest.raises(Denied):
        verify_receipt(tampered, pin, public)
    req["parameter"] = control.binding("b"*64, 0)
    with pytest.raises(Denied):
        _check_signature(req, public["public_key"], DOMAIN)


class Memory:
    def __init__(self, value=0):
        self.value = value
        self.writes = []

    def read(self):
        return self.value

    def write(self, value):
        self.value = value
        self.writes.append(value)


@pytest.mark.parametrize("stage", ["apply", "rollback-before", "rollback-after"])
def test_recover_process_like_reopen(tmp_path, control, stage):
    path = tmp_path/"journal.sqlite"
    tx, binding = str(uuid4()), control.binding("a"*64,0)
    baseline = 0 if control.desired != 0 else 1
    io = Memory(baseline)
    class Fault:
        def read(self):
            return io.read()
        def write(self, value):
            if stage != "rollback-before":
                io.write(value)
            raise OSError("crash")
    with sqlite3.connect(path) as db:
        engine = Transactions(db)
        if stage == "apply":
            with pytest.raises(OSError):
                engine.execute(control,tx,binding,"apply","boot",Fault(),expected=baseline)
        else:
            engine.execute(control,tx,binding,"apply","boot",io,expected=baseline)
            with pytest.raises(OSError):
                engine.execute(control,tx,binding,"rollback","boot",Fault())
    with sqlite3.connect(path) as db:
        engine = Transactions(db)
        assert engine.execute(control,tx,binding,"rollback","boot",io)["phase"] == "restored"
        assert engine.execute(control,tx,binding,"rollback","boot",io)["value_after"] == baseline
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_ownership_drift_and_boot(control):
    with sqlite3.connect(":memory:") as db:
        engine = Transactions(db)
        baseline = 0 if control.desired != 0 else 1
        io = Memory(baseline)
        tx, binding = str(uuid4()), control.binding("a"*64,0)
        engine.execute(control,tx,binding,"apply","boot",io,expected=baseline)
        with pytest.raises(Denied, match="owned"):
            engine.execute(control,str(uuid4()),binding,"apply","boot",io)
        io.value = next(v for v in range(4) if v not in (baseline,control.desired))
        with pytest.raises(Denied, match="External"):
            engine.execute(control,tx,binding,"rollback","boot",io)
        io.value = control.desired
        with pytest.raises(Denied, match="this boot"):
            engine.execute(control,tx,binding,"rollback","other",io)
        assert io.value == control.desired


def test_approved_initial_and_compliance(control):
    with sqlite3.connect(":memory:") as db:
        engine = Transactions(db)
        with pytest.raises(Denied, match="Initial"):
            engine.execute(control,str(uuid4()),"binding","apply","boot",Memory(control.desired),expected=0 if control.desired != 0 else 1)
        io, tx = Memory(control.desired), str(uuid4())
        for action in ("apply","apply","rollback"):
            assert engine.execute(control,tx,"binding",action,"boot",io)["phase"] == "compliant"
        assert not io.writes
