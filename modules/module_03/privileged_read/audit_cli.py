"""Offline SG03 evidence merge CLI; no remote actions or sysctl writes."""
from __future__ import annotations

import argparse
import base64
import binascii
import json
from pathlib import Path
from typing import Any

from .assessment import SignedExchange, assess_authenticated


def _read_json(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    if not 0 < len(data) <= 200_000:
        raise ValueError("Input size invalid")
    parsed = json.loads(data)
    if type(parsed) is not dict:
        raise ValueError("Expected JSON object")
    return parsed


def _decode(value: Any) -> bytes:
    if type(value) is not str or len(value) > 90_000:
        raise ValueError("Invalid signed document encoding")
    try:
        return base64.b64decode(value, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise ValueError("Malformed base64 signed document") from exc


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--exchanges", required=True, type=Path)
    parser.add_argument("--agent-pin", required=True, type=Path)
    parser.add_argument("--broker-pin", required=True, type=Path)
    parser.add_argument("--controller-pin", required=True, type=Path)
    parser.add_argument("--server-id", required=True)
    args = parser.parse_args()
    try:
        inputs = _read_json(args.exchanges)
        if set(inputs) - {"fs.protected_hardlinks", "fs.protected_symlinks"}:
            raise ValueError("Unexpected parameter")
        exchanges: dict[str, SignedExchange] = {}
        for key, item in inputs.items():
            if type(item) is not dict or set(item) != {"request_b64", "response_b64"}:
                raise ValueError("Invalid exchange")
            exchanges[key] = SignedExchange(
                _decode(item["request_b64"]), _decode(item["response_b64"])
            )
        report = assess_authenticated(
            _read_json(args.baseline), exchanges,
            agent_pin=_read_json(args.agent_pin),
            broker_pin=_read_json(args.broker_pin),
            controller_pin=_read_json(args.controller_pin),
            expected_server_id=args.server_id,
        )
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"status": "ERROR", "reason": type(exc).__name__}))
        return 2
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if report["e2e_status"] == "VERIFIED" else 3


if __name__ == "__main__":
    raise SystemExit(main())
