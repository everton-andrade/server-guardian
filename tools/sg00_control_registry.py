"""Strict, immutable control registry. Never imports module implementations."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from sg00_hardening_contract import ContractError, ControlSpec, load_control

MAX_REGISTRY_BYTES = 256_000


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("Duplicate JSON field")
        result[key] = value
    return result


def _reject_constant(_: str) -> None:
    raise ContractError("Non-finite number")


@dataclass(frozen=True)
class Registry:
    controls: tuple[ControlSpec, ...]

    def lookup(self, control_id: str) -> ControlSpec:
        for control in self.controls:
            if control.control_id == control_id:
                return control
        raise ContractError("Unregistered control")

    @classmethod
    def from_bytes(cls, body: bytes) -> Registry:
        if type(body) is not bytes or not 0 < len(body) <= MAX_REGISTRY_BYTES:
            raise ContractError("Invalid registry size")
        try:
            root = json.loads(body.decode("utf-8"), object_pairs_hook=_no_duplicates,
                              parse_constant=_reject_constant)
        except (ValueError, UnicodeError) as exc:
            raise ContractError("Invalid registry JSON") from exc
        if not isinstance(root, dict) or set(root) != {"schema_version", "controls"}:
            raise ContractError("Unexpected registry structure")
        if type(root["schema_version"]) is not int or root["schema_version"] != 1:
            raise ContractError("Unsupported registry schema")
        entries = root["controls"]
        if not isinstance(entries, list) or len(entries) > 500:
            raise ContractError("Invalid control count")
        controls = tuple(load_control(entry) for entry in entries)
        ids = [control.control_id for control in controls]
        if len(ids) != len(set(ids)):
            raise ContractError("Duplicate control ID")
        return cls(controls=controls)

    @classmethod
    def from_file(cls, path: Path) -> Registry:
        if path.is_symlink() or not path.is_file():
            raise ContractError("Registry must be a regular file")
        if path.stat().st_size > MAX_REGISTRY_BYTES:
            raise ContractError("Registry too large")
        return cls.from_bytes(path.read_bytes())
