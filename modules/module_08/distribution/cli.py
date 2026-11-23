"""Offline client-side licensing CLI. Never emits commercial signatures."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from ..activation.manager import (
    check_stored_activation,
    create_activation_request,
    import_activation,
)
from ..activation.storage import store_once
from ..crypto.verifier import verify_license
from .trust import load_trusted_keys, read_bounded_file


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m modules.module_08.distribution.cli")
    parser.add_argument("--trusted-keys", required=True, type=Path)
    parser.add_argument("--keys-sha256", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("verify", "request", "import", "activation-status"):
        item = sub.add_parser(command)
        item.add_argument("--license", type=Path, required=True)
        if command != "verify":
            item.add_argument("--identity", type=Path, required=True)
            item.add_argument("--activation", type=Path, required=command != "request")
            if command == "import":
                item.add_argument("--certificate", type=Path, required=True)
        if command == "request":
            item.add_argument("--output", type=Path, required=True)
    return parser


def _display(status: str, **fields: str | bool | None) -> None:
    print(json.dumps({"status": status, **fields}, sort_keys=True))


def main(argv: Sequence[str] | None = None) -> int:
    """Return 0 only for successful checks/operations; do not leak file data."""
    arguments = _parser().parse_args(argv)
    try:
        keys = load_trusted_keys(
            arguments.trusted_keys, expected_sha256=arguments.keys_sha256,
        )
        license_document = read_bounded_file(arguments.license, limit=65536)
        if arguments.command == "verify":
            result = verify_license(license_document, keys)
            _display(result.status.value)
            return 0 if result.authenticated else 1
        if arguments.command == "request":
            request = create_activation_request(
                license_document, keys, arguments.identity,
            )
            store_once(arguments.output, request)
            _display("request_created", output=str(arguments.output))
            return 0
        if arguments.command == "import":
            certificate = read_bounded_file(arguments.certificate, limit=8192)
            # The input certificate is not overwritten: output path is
            # explicitly selected as a separate persistent destination.
            result = import_activation(
                license_document, certificate, keys,
                arguments.identity, arguments.activation,
            )
        else:
            result = check_stored_activation(
                license_document, keys, arguments.identity, arguments.activation,
            )
        _display(result.status.value, activated=result.activated)
        return 0 if result.activated else 1
    except (OSError, ValueError, TypeError) as exc:
        _display("error", reason=type(exc).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
