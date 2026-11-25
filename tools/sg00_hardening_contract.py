"""Module 00: immutable declarations for future hardening adapters.

This module does not execute commands, access privileged brokers, or modify files.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re
from typing import Any, Mapping

SCHEMA_VERSION = 1
CONTROL_ID = re.compile(r"^SG-(?:02|03|04|05|06|07)-[A-Z0-9][A-Z0-9_-]{2,63}$")
RESOURCE_ID = re.compile(r"^[a-z][a-z0-9_.:-]{2,127}$")
PERMISSION = re.compile(r"^[a-z][a-z0-9_.:-]{2,127}$")


class ContractError(ValueError):
    """Invalid or unsupported hardening declaration."""


class Phase(str, Enum):
    PRECHECK = "precheck"
    BACKUP = "backup"
    APPLY = "apply"
    VERIFY = "verify"
    ROLLBACK = "rollback"


@dataclass(frozen=True)
class ControlSpec:
    """Metadata only: an ID never grants execution permission."""

    schema_version: int
    control_id: str
    module_id: str
    description: str
    resource: str
    privilege: str
    risk: str
    reversible: bool
    requires_backup: bool
    supported_distributions: tuple[str, ...]

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != SCHEMA_VERSION:
            raise ContractError("Unsupported control schema")
        if not isinstance(self.control_id, str) or not CONTROL_ID.fullmatch(self.control_id):
            raise ContractError("Invalid control ID")
        if self.module_id not in {"02", "03", "04", "05", "06", "07"}:
            raise ContractError("Unsupported module")
        if not self.control_id.startswith(f"SG-{self.module_id}-"):
            raise ContractError("Control module mismatch")
        if not isinstance(self.description, str) or not 4 <= len(self.description) <= 300:
            raise ContractError("Invalid description")
        if not isinstance(self.resource, str) or not RESOURCE_ID.fullmatch(self.resource):
            raise ContractError("Invalid resource token")
        if not isinstance(self.privilege, str) or not PERMISSION.fullmatch(self.privilege):
            raise ContractError("Invalid privilege token")
        if self.risk not in {"low", "medium", "high", "critical"}:
            raise ContractError("Unknown risk")
        if type(self.reversible) is not bool or type(self.requires_backup) is not bool:
            raise ContractError("Invalid boolean policy")
        if not isinstance(self.supported_distributions, tuple) or not self.supported_distributions:
            raise ContractError("At least one distribution required")
        if set(self.supported_distributions) - {"ubuntu", "debian", "rocky"}:
            raise ContractError("Unsupported distribution")
        if len(set(self.supported_distributions)) != len(self.supported_distributions):
            raise ContractError("Duplicate distribution")
        if self.privilege != "read_only" and not self.requires_backup:
            raise ContractError("Mutation controls must require backup")


CONTROL_FIELDS = frozenset(ControlSpec.__dataclass_fields__)


def load_control(document: Mapping[str, Any]) -> ControlSpec:
    """Parse untrusted metadata with exact fields and strict JSON-shaped types."""
    if not isinstance(document, dict) or set(document) != CONTROL_FIELDS:
        raise ContractError("Unknown or missing control fields")
    allowed_tuple = document["supported_distributions"]
    if type(allowed_tuple) is not list:
        raise ContractError("Distributions must be a JSON array")
    fields = dict(document)
    fields["supported_distributions"] = tuple(allowed_tuple)
    try:
        return ControlSpec(**fields)
    except (TypeError, ValueError) as exc:
        raise ContractError("Invalid control declaration") from exc


@dataclass(frozen=True)
class StepOutcome:
    phase: Phase
    ok: bool
    evidence_ref: str
    detail: str

    def __post_init__(self) -> None:
        if not isinstance(self.phase, Phase) or type(self.ok) is not bool:
            raise ContractError("Invalid outcome")
        if not isinstance(self.evidence_ref, str) or not RESOURCE_ID.fullmatch(self.evidence_ref):
            raise ContractError("Invalid evidence reference")
        if not isinstance(self.detail, str) or len(self.detail) > 400:
            raise ContractError("Invalid step details")


class HardeningAdapter:
    """Pure interface: module owners implement each phase separately."""

    def precheck(self, context: Mapping[str, Any]) -> StepOutcome:
        raise NotImplementedError

    def backup(self, context: Mapping[str, Any]) -> StepOutcome:
        raise NotImplementedError

    def apply(self, context: Mapping[str, Any]) -> StepOutcome:
        raise NotImplementedError

    def verify(self, context: Mapping[str, Any]) -> StepOutcome:
        raise NotImplementedError

    def rollback(self, context: Mapping[str, Any]) -> StepOutcome:
        raise NotImplementedError
