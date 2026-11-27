"""Versioned SG01 display contract; not a security attestation."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..adapters.sg07_analysis import SG07Analysis, parse_sg07_analysis
from .inventory import Inventory


class SourceContractError(ValueError):
    """An external presentation contract is malformed or unsupported."""


@dataclass(frozen=True)
class SourceContract:
    """Validated imported source records, always unauthenticated."""

    schema_version: str
    inventory: Inventory
    analysis: SG07Analysis | None
    source_status: str = "EXTERNAL_UNVERIFIED"

    @property
    def readiness(self) -> str:
        return "BLOCKED"

    @classmethod
    def parse(cls, payload: Any) -> SourceContract:
        if not isinstance(payload, dict) or set(payload) != {
            "schema_version", "sources"
        }:
            raise SourceContractError("Invalid SG01 contract envelope")
        if type(payload["schema_version"]) is not str or payload["schema_version"] != "1":
            raise SourceContractError("Unsupported SG01 contract version")
        sources = payload["sources"]
        if not isinstance(sources, dict) or not {"sg02"} <= set(sources) or not set(sources) <= {"sg02", "sg07"}:
            raise SourceContractError("Invalid source set")
        sg02 = sources["sg02"]
        if not isinstance(sg02, dict) or set(sg02) != {"format", "payload"}:
            raise SourceContractError("Invalid SG02 record")
        if sg02["format"] != "sg02.inventory/0.1":
            raise SourceContractError("Unsupported SG02 format")
        try:
            inventory = Inventory.parse(sg02["payload"], origin="external_unverified")
        except ValueError as exc:
            raise SourceContractError("Invalid SG02 inventory") from exc
        analysis = None
        if "sg07" in sources:
            sg07 = sources["sg07"]
            if not isinstance(sg07, dict) or set(sg07) != {"format", "payload"}:
                raise SourceContractError("Invalid SG07 record")
            if sg07["format"] != "sg07.analysis/provisional":
                raise SourceContractError("Unsupported SG07 format")
            try:
                analysis = parse_sg07_analysis(sg07["payload"], simulated=False)
            except ValueError as exc:
                raise SourceContractError("Invalid SG07 analysis") from exc
        return cls("1", inventory, analysis)
