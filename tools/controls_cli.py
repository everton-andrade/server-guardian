"""Installable control catalog and signed runtime operations."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from control_catalog import Catalog
from control_broker import broker, recover, request_new, verify_receipt
from p2_signed_policy import Denied
from sg00.identity import read_public


def remote(target, state, pin, control, tx, action, plan_hash, expected):
    request = request_new(state, pin, control, tx, action, plan_hash, expected)
    command = ["sudo", "/opt/server-guardian-hardlinks/sg-controls", "broker"]
    if target:
        command = [
            "ssh",
            "-F",
            str(Path(target["ssh_config"]).resolve()),
            "-T",
            "-o",
            "StrictHostKeyChecking=yes",
            "-o",
            "GlobalKnownHostsFile=/dev/null",
            "-o",
            "UserKnownHostsFile=" + str(Path(target["known_hosts"]).resolve()),
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            "default",
            "sudo -n /opt/server-guardian-hardlinks/sg-controls broker",
        ]
    result = subprocess.run(
        command,
        input=json.dumps(request).encode(),
        capture_output=True,
        check=True,
        timeout=30,
    )
    signed = json.loads(result.stdout)
    verify_receipt(
        signed, pin, read_public(state / "identity.json", "controller"), request
    )
    return signed


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("catalog")
    sub.add_parser("version")
    check = sub.add_parser("validate")
    check.add_argument("directory", type=Path, nargs="?")
    sub.add_parser("broker")
    sub.add_parser(
        "boot", help="Local root only: enforce existing approved persistent policies"
    )
    enroll = sub.add_parser("enroll")
    enroll.add_argument("identity", type=Path)
    recovery = sub.add_parser("recover")
    recovery.add_argument("transaction")
    recovery.add_argument("--confirm", action="store_true")
    recovery.add_argument("--legacy", action="store_true")
    proof = sub.add_parser("verify")
    proof.add_argument("receipt", type=Path)
    proof.add_argument("--pin", type=Path, required=True)
    proof.add_argument("--controller", type=Path)
    run = sub.add_parser("run")
    run.add_argument("operation", choices=("status", "apply", "rollback"))
    run.add_argument("control")
    run.add_argument("transaction")
    run.add_argument("--state", type=Path, required=True)
    run.add_argument("--pin", type=Path, required=True)
    run.add_argument("--plan-hash", required=True)
    run.add_argument("--expected", type=int)
    run.add_argument("--confirm", action="store_true")
    for name in ("plan", "execute", "reconcile"):
        cmd = sub.add_parser(name)
        cmd.add_argument("group", type=Path)
        cmd.add_argument("--journal", type=Path, required=True)
        if name == "plan":
            cmd.add_argument("control")
            cmd.add_argument("--output", type=Path, required=True)
        elif name == "execute":
            cmd.add_argument("plan", type=Path)
            cmd.add_argument("--confirm", action="store_true")
        else:
            cmd.add_argument("batch")
    args = p.parse_args()
    try:
        if args.action in ("plan", "execute", "reconcile"):
            from control_plans import create_plan, run_plan, reconcile

            if args.action == "plan":
                result = create_plan(
                    args.group, args.journal, args.control, args.output
                )
            elif args.action == "execute":
                result = run_plan(args.group, args.journal, args.plan, args.confirm)
            else:
                result = reconcile(args.group, args.journal, args.batch)
        elif args.action in ("catalog", "validate"):
            cat = (
                Catalog(args.directory)
                if getattr(args, "directory", None)
                else Catalog()
            )
            result = [c.declaration for c in cat.controls]
        elif args.action == "version":
            metadata = Path(__file__).resolve().parent / "product-identity.json"
            if metadata.exists():
                result = json.loads(metadata.read_text())
            else:
                from release_identity import identity
                result = identity()
        elif args.action == "boot":
            from persistent_boot import enforce
            from control_broker import STATE

            result = enforce(STATE)
            if result["failed"]:
                print(json.dumps(result, ensure_ascii=False, indent=2))
                p.exit(2)
        elif args.action == "broker":
            result = broker(sys.stdin.buffer.read(4097))
        elif args.action == "enroll":
            from sg_hardlinks import enroll

            result = enroll(args.identity)
        elif args.action == "recover":
            result = recover(args.transaction, args.confirm, legacy=args.legacy)
        elif args.action == "verify":
            result = verify_receipt(
                json.loads(args.receipt.read_text()),
                json.loads(args.pin.read_text()),
                read_public(args.controller, "controller") if args.controller else None,
            )
        else:
            if args.operation != "status" and not args.confirm:
                raise Denied("Explicit --confirm required")
            result = remote(
                None,
                args.state,
                json.loads(args.pin.read_text()),
                Catalog().lookup(args.control),
                args.transaction,
                args.operation,
                args.plan_hash,
                "any" if args.expected is None else args.expected,
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.action in ("execute", "reconcile") and result["status"] not in (
            ("completed", "restored") if args.action == "reconcile" else ("completed",)
        ):
            p.exit(2)
        if args.action == "recover" and result["result"].get("persistence", {}).get(
            "reboot_required"
        ):
            p.exit(2)
    except (
        ImportError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as exc:
        p.exit(2, "Server Guardian: " + str(exc) + "\n")


if __name__ == "__main__":
    main()
