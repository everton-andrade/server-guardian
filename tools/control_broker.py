"""Approved sysctl controls using the existing authorization and receipt mechanisms."""

import fcntl
import json
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

from control_catalog import Catalog, digest, load
from p2_execution_receipts import DOMAIN as RECEIPT_DOMAIN, _signed_document
from p2_signed_policy import Denied, _claim, _policy, _safe_file, canonical
from sg00.identity import read_public, sign, verify
from sg00_sysctl_policy import _validate, _check_signature, unique_object
from sysctl_engine import Sysctl, Transactions

STATE = Path("/var/lib/server-guardian-hardlinks")
PURPOSE = "sg.controls.runtime.v1"
DOMAIN = b"server-guardian/controls/runtime/authorization/v1\0"
SCHEMA = "sg.controls.receipt.v1"
LOCAL = "sg.controls.local-recovery.v1"
ACTIONS = ("status", "apply", "rollback")
BINDING = re.compile(
    r"(SG-03-[A-Z0-9_-]+)@([0-9]+\.[0-9]+\.[0-9]+):([0-9a-f]{64}):([0-9a-f]{64}):(any|-?[0-9]{1,10})\Z"
)


@contextmanager
def locked(state=STATE):
    _policy(state, require_root=True)
    with (state / "changes.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        dbpath = state / "changes.sqlite3"
        if dbpath.exists():
            _safe_file(dbpath)
            if dbpath.stat().st_mode & 0o077:
                raise Denied("Unsafe journal mode")
        db = sqlite3.connect(dbpath)
        dbpath.chmod(0o600)
        try:
            yield Transactions(db)
        finally:
            db.close()


def executor(txs, control):
    if control.declaration["scope"] == "persistent":
        from persistent_sysctl import PersistentTransactions

        return PersistentTransactions(txs)
    return txs


def parse_binding(binding):
    if not isinstance(binding, str):
        raise Denied("Invalid control binding")
    match = BINDING.fullmatch(binding)
    if not match:
        raise Denied("Invalid control binding")
    return match.groups()


def request_new(controller, pin, control, tx, action, plan_hash, expected="any"):
    now = datetime.now(timezone.utc)
    public = read_public(controller / "identity.json", "controller")
    body = dict(
        schema=1,
        purpose=PURPOSE,
        operation=action,
        parameter=control.binding(plan_hash, expected),
        request_id=str(uuid4()),
        execution_id=str(UUID(tx)),
        controller_id=public["id"],
        server_id=pin["server_id"],
        nonce=secrets.token_hex(24),
        issued_at=now.isoformat().replace("+00:00", "Z"),
        expires_at=(now + timedelta(seconds=90)).isoformat().replace("+00:00", "Z"),
    )
    return dict(body, signature=sign(DOMAIN + canonical(body), controller))


def broker(body, state=STATE):
    if os.geteuid() != 0 or not 0 < len(body) <= 4096:
        raise Denied("Root broker and bounded message required")
    request = json.loads(body, object_pairs_hook=unique_object)
    if not isinstance(request, dict):
        raise Denied("Expected authorization object")
    binding = request.get("parameter")
    control_id, version, control_hash, _, expected = parse_binding(binding)
    policy = _policy(state, require_root=True)
    _validate(
        request,
        policy,
        datetime.now(timezone.utc),
        purpose=PURPOSE,
        operations=ACTIONS,
        parameters=(binding,),
    )
    _check_signature(request, policy["controller_public_key"], DOMAIN)
    with locked(state) as txs:
        policy = _policy(state, require_root=True)
        _validate(
            request,
            policy,
            datetime.now(timezone.utc),
            purpose=PURPOSE,
            operations=ACTIONS,
            parameters=(binding,),
        )
        _check_signature(request, policy["controller_public_key"], DOMAIN)
        row = txs.row(request["execution_id"])
        # Recovery keeps the original approved specification across software updates.
        control = (
            load(json.loads(row["declaration"]))
            if row
            else Catalog().lookup(control_id)
        )
        if (control.id, control.declaration["version"], control.hash) != (
            control_id,
            version,
            control_hash,
        ):
            raise Denied("Installed control version or digest mismatch")
        if request["operation"] == "apply":
            from sg00.inventory import os_release

            if not control.applicable(os_release()):
                raise Denied("Unsupported OS version")
            if "free" not in control.declaration["editions"]:
                from control_entitlement import require_entitlement

                require_entitlement(state, policy["server_id"])
        if request["operation"] == "apply" and expected == "any":
            raise Denied("Apply requires the approved initial value")
        _claim(state, request)
        result = executor(txs, control).execute(
            control,
            request["execution_id"],
            binding,
            request["operation"],
            Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            Sysctl(control.parameter),
            expected=None if expected == "any" else int(expected),
        )
        from sg00.inventory import os_release

        result["executor_build"] = Path(__file__).resolve().parent.name
        result["platform"] = os_release()
        result["applicable"] = control.applicable(result["platform"])
        result["boot_receipts"] = [
            e
            for e in txs.events(request["execution_id"])
            if e["schema"] == "sg.controls.boot.v1"
            and e["boot_id"] == result["boot_id"]
        ]
        result["local_recoveries"] = [
            e
            for e in txs.events(request["execution_id"])
            if e["schema"] == LOCAL and not e.get("legacy")
        ]
        receipt = _signed_document(
            state,
            dict(
                schema=SCHEMA,
                request=request,
                control=control.declaration,
                result=result,
            ),
            require_root=True,
        )
        txs.save_receipt(request["execution_id"], receipt)
        return receipt


def recover(tx, confirm, state=STATE, legacy=False):
    if os.geteuid() != 0 or not confirm:
        raise Denied("Local root authorization and --confirm required")
    tx = str(UUID(tx))
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    with locked(state) as txs:
        if legacy:
            from sg_hardlinks import transition, read_current, set_current

            result = transition(
                txs.db,
                dict(execution_id=tx, operation="rollback"),
                boot,
                read_current,
                set_current,
            )
            control = None
            binding = None
        else:
            row = txs.row(tx)
            if not row:
                raise Denied("Transaction not found")
            control = load(json.loads(row["declaration"]))
            binding = row["binding"]
            result = executor(txs, control).execute(
                control, tx, binding, "rollback", boot, Sysctl(control.parameter)
            )
        unsigned = dict(
            schema=LOCAL,
            server_id=_policy(state, require_root=True)["server_id"],
            transaction_id=tx,
            control=control.declaration if control else None,
            parameter=control.parameter if control else "fs.protected_hardlinks",
            binding=binding,
            actor_uid=os.getuid(),
            sudo_uid=os.environ.get("SUDO_UID"),
            legacy=legacy,
            time=datetime.now(timezone.utc).isoformat(),
            result=result,
        )
        receipt = _signed_document(state, unsigned, require_root=True)
        txs.save_receipt(tx, receipt)
        return receipt


def pending_file_recovery(control, result):
    persistence = result.get("persistence", {})
    return (
        control.get("scope") == "persistent"
        and result.get("phase") == "restoring"
        and persistence.get("configuration_restored") is True
        and persistence.get("reboot_required") is True
    )


def verify_receipt(receipt, pin, controller=None, expected=None):
    unsigned = dict(receipt)
    signature = unsigned.pop("signature")
    if not verify(RECEIPT_DOMAIN + canonical(unsigned), signature, pin):
        raise Denied("Invalid broker receipt signature")
    if expected is not None and unsigned["schema"] != SCHEMA:
        raise Denied("Expected receipt bound to the current request")
    if unsigned["schema"] == "sg.controls.boot.v1":
        control = load(unsigned["control"])
        str(UUID(unsigned["transaction_id"]))
        str(UUID(unsigned["boot_id"]))
        if (
            unsigned["server_id"] != pin["server_id"]
            or unsigned["actor_uid"] != 0
            or control.declaration["scope"] != "persistent"
        ):
            raise Denied("Boot receipt scope mismatch")
        result = unsigned["result"]
        if result["phase"] not in ("boot_applied", "boot_failed"):
            raise Denied("Unknown boot outcome")
        if result["phase"] == "boot_applied":
            from persistent_sysctl import Configuration

            if result["value_after"] != control.desired or result[
                "file_sha256"
            ] != digest(dict(body=Configuration(control).body, mode=0o644)):
                raise Denied("Boot receipt postcondition mismatch")
        return result
    if unsigned["schema"] == LOCAL:
        if unsigned["server_id"] != pin["server_id"]:
            raise Denied("Local recovery server mismatch")
        str(UUID(unsigned["transaction_id"]))
        if pending_file_recovery(unsigned.get("control") or {}, unsigned["result"]):
            return unsigned["result"]
        if unsigned["result"]["phase"] not in ("restored", "compliant"):
            raise Denied("Unexpected local recovery phase")
        if unsigned["result"]["value_after"] != unsigned["result"]["backup"]:
            raise Denied("Local recovery postcondition mismatch")
        return unsigned["result"]
    if unsigned["schema"] != SCHEMA or controller is None:
        raise Denied("Unknown receipt schema")
    req = unsigned["request"]
    if (
        req.get("purpose") != PURPOSE
        or req.get("operation") not in ACTIONS
        or req.get("server_id") != pin["server_id"]
        or req.get("controller_id") != controller["id"]
        or (expected is not None and expected != req)
    ):
        raise Denied("Receipt request mismatch")
    control = load(unsigned["control"])
    control_id, version, sha, plan, expected_value = parse_binding(req["parameter"])
    if (control.id, control.declaration["version"], control.hash) != (
        control_id,
        version,
        sha,
    ):
        raise Denied("Receipt control mismatch")
    intent = dict(req)
    ctrl_signature = intent.pop("signature")
    if not verify(DOMAIN + canonical(intent), ctrl_signature, controller):
        raise Denied("Invalid Controller signature")
    if (
        req["operation"] == "apply"
        and unsigned["result"]["value_after"] != control.desired
    ):
        raise Denied("Signed application postcondition mismatch")
    if (
        req["operation"] == "apply"
        and control.declaration["scope"] == "persistent"
        and unsigned["result"].get("persistence", {}).get("file_matches") is not True
    ):
        raise Denied("Signed persistent file postcondition mismatch")
    if (
        req["operation"] == "rollback"
        and not pending_file_recovery(control.declaration, unsigned["result"])
        and unsigned["result"]["value_after"] != unsigned["result"]["backup"]
    ):
        raise Denied("Signed rollback postcondition mismatch")
    for event in unsigned["result"].get("boot_receipts", []):
        if (
            event["transaction_id"] != req["execution_id"]
            or event["control"] != unsigned["control"]
            or event["boot_id"] != unsigned["result"]["boot_id"]
        ):
            raise Denied("Boot receipt transaction mismatch")
        verify_receipt(event, pin)
    for local in unsigned["result"].get("local_recoveries", []):
        if (
            local["transaction_id"] != req["execution_id"]
            or local["control"] != unsigned["control"]
        ):
            raise Denied("Local recovery transaction mismatch")
        verify_receipt(local, pin)
    return unsigned["result"]
