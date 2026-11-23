"""Dependency-inversion interfaces; no implementation or side effects."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Protocol, runtime_checkable
from uuid import UUID

from .models import (
    ControlAuditResult,
    ControlDefinition,
    Evidence,
    Inventory,
    RequestEnvelope,
    ResponseEnvelope,
    TransactionResult,
)


@runtime_checkable
class TransportInterface(Protocol):
    def exchange(self, request: RequestEnvelope) -> ResponseEnvelope:
        """Send a signed request and validate the signed response."""


@runtime_checkable
class ControlInterface(Protocol):
    @property
    def definition(self) -> ControlDefinition:
        """Return immutable control metadata."""

    def audit(self, inventory: Inventory) -> ControlAuditResult:
        """Assess without changing system state."""

    def precheck(self, inventory: Inventory) -> TransactionResult:
        """Validate operational safety before mutation."""

    def backup(self, execution_id: UUID) -> TransactionResult:
        """Capture restorable state when applicable."""

    def apply(self, execution_id: UUID) -> TransactionResult:
        """Apply only the approved control changes."""

    def verify(self, execution_id: UUID) -> TransactionResult:
        """Independently verify the effective final state."""

    def rollback(self, execution_id: UUID) -> TransactionResult:
        """Restore only resources owned by this control."""


@runtime_checkable
class TransactionInterface(Protocol):
    def execute(
        self, control: ControlInterface, inventory: Inventory
    ) -> TransactionResult:
        """Enforce precheck, backup, apply, verify and recovery."""


@runtime_checkable
class EvidenceInterface(Protocol):
    def collect(
        self, control_id: str, source: str, content: bytes
    ) -> Evidence:
        """Sanitize before storing; return content hash and metadata."""

    def verify(self, evidence: Evidence) -> bool:
        """Verify persisted evidence against its digest."""


@runtime_checkable
class InventoryInterface(Protocol):
    def collect(self, execution_id: UUID, server_id: UUID) -> Inventory:
        """Collect a signed read-only inventory."""


@runtime_checkable
class ConfigurationInterface(Protocol):
    def load(self, paths: tuple[Path, ...]) -> Mapping[str, Any]:
        """Validate and merge YAML with secure precedence."""


@runtime_checkable
class CryptoInterface(Protocol):
    def sign(self, payload: bytes, key_id: str) -> bytes:
        """Sign canonical bytes with an authorized private key."""

    def verify(
        self, payload: bytes, signature: bytes, key_id: str
    ) -> bool:
        """Verify using a trusted public key."""
