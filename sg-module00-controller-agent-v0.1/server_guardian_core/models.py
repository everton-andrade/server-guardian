"""Validated, immutable protocol models for Server Guardian."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Any, Mapping
from uuid import UUID
from types import MappingProxyType
import json
import math

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    field_serializer,
    model_validator,
)

Identifier = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_.-]+$")]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Signature = Annotated[str, StringConstraints(min_length=1)]


def _freeze_json(value: Any) -> Any:
    """Copy, validate, and recursively freeze JSON-compatible values."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    if isinstance(value, (dict, MappingProxyType)):
        if not all(isinstance(k, str) for k in value):
            raise ValueError("JSON object keys must be strings")
        return MappingProxyType({k: _freeze_json(v) for k, v in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(_freeze_json(v) for v in value)
    raise ValueError("Unsupported or non-finite JSON value")


def _thaw_json(value: Any) -> Any:
    """Produce mutable standard JSON-compatible values for serialization."""
    if isinstance(value, Mapping):
        return {k: _thaw_json(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_thaw_json(v) for v in value]
    return value



class StrictModel(BaseModel):
    """Immutable contract with forbidden unknown fields."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Operation(str, Enum):
    AUDIT = "audit"
    PRECHECK = "precheck"
    BACKUP = "backup"
    APPLY = "apply"
    VERIFY = "verify"
    ROLLBACK = "rollback"


class AuditStatus(str, Enum):
    COMPLIANT = "compliant"
    NON_COMPLIANT = "non_compliant"
    NOT_APPLICABLE = "not_applicable"
    NOT_SUPPORTED = "not_supported"
    ERROR = "error"


class ExecutionStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    PARTIAL = "partial"
    REJECTED = "rejected"
    PENDING_RECONCILIATION = "pending_reconciliation"


class Risk(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Permission(str, Enum):
    AUDIT = "audit"
    APPLY = "apply"
    ROLLBACK = "rollback"
    UPDATE_AGENT = "update_agent"
    ADMIN = "admin"


class SignedModel(StrictModel):
    """Signature covers canonical serialized unsigned fields."""

    signature: Signature


class RequestEnvelope(SignedModel):
    protocol_version: Identifier
    request_id: UUID
    controller_id: UUID
    server_id: UUID
    operation: Operation
    profile: Identifier
    parameters: Mapping[str, Any] = Field(default_factory=dict)
    issued_at: datetime
    expires_at: datetime
    nonce: Signature

    @field_validator('parameters', mode="after")
    @classmethod
    def freeze_payload(cls, value: Mapping[str, Any]) -> Mapping[str, Any]:
        return _freeze_json(value)

    @field_serializer('parameters')
    def serialize_payload(self, value: Mapping[str, Any]) -> dict[str, Any]:
        return _thaw_json(value)

    @field_validator("issued_at", "expires_at")
    @classmethod
    def require_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must have a UTC offset")
        if value.utcoffset().total_seconds() != 0:
            raise ValueError("Timestamp must be UTC")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def check_window(self) -> "RequestEnvelope":
        if self.expires_at <= self.issued_at:
            raise ValueError("expires_at must follow issued_at")
        return self


class ErrorDetail(StrictModel):
    code: Identifier
    category: Identifier
    stage: Identifier
    message: str
    retryable: bool = False


class ResponseEnvelope(SignedModel):
    protocol_version: Identifier
    response_id: UUID
    request_id: UUID
    server_id: UUID
    agent_version: Identifier
    started_at: datetime
    completed_at: datetime | None
    status: ExecutionStatus
    result: Mapping[str, Any] = Field(default_factory=dict)
    evidence_manifest_hash: Sha256 | None = None
    error: ErrorDetail | None = None

    @field_validator('result', mode="after")
    @classmethod
    def freeze_payload(cls, value: Mapping[str, Any]) -> Mapping[str, Any]:
        return _freeze_json(value)

    @field_serializer('result')
    def serialize_payload(self, value: Mapping[str, Any]) -> dict[str, Any]:
        return _thaw_json(value)

    @field_validator("started_at", "completed_at")
    @classmethod
    def require_utc(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must have a UTC offset")
        if value.utcoffset().total_seconds() != 0:
            raise ValueError("Timestamp must be UTC")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def check_times(self) -> "ResponseEnvelope":
        if self.completed_at is not None:
            if self.completed_at < self.started_at:
                raise ValueError("completed_at precedes started_at")
        return self


class Evidence(StrictModel):
    evidence_id: UUID
    control_id: Identifier
    kind: Identifier
    collected_at: datetime
    source: str
    sha256: Sha256
    sanitized: bool

    @field_validator("collected_at")
    @classmethod
    def require_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must be timezone-aware")
        if value.utcoffset().total_seconds() != 0:
            raise ValueError("Timestamp must be UTC")
        return value.astimezone(timezone.utc)


class ControlAuditResult(StrictModel):
    control_id: Identifier
    control_version: int = Field(ge=1)
    status: AuditStatus
    observed: Mapping[str, Any] = Field(default_factory=dict)
    expected: Mapping[str, Any] = Field(default_factory=dict)
    risk: Risk
    evidence_ids: tuple[UUID, ...] = ()
    methodology: str = Field(min_length=1)
    checked_at: datetime
    error: ErrorDetail | None = None

    @field_validator('observed', 'expected', mode="after")
    @classmethod
    def freeze_payload(cls, value: Mapping[str, Any]) -> Mapping[str, Any]:
        return _freeze_json(value)

    @field_serializer('observed', 'expected')
    def serialize_payload(self, value: Mapping[str, Any]) -> dict[str, Any]:
        return _thaw_json(value)

    @field_validator("checked_at")
    @classmethod
    def require_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must be timezone-aware")
        if value.utcoffset().total_seconds() != 0:
            raise ValueError("Timestamp must be UTC")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def check_error(self) -> "ControlAuditResult":
        if self.status == AuditStatus.ERROR and self.error is None:
            raise ValueError("error detail required for error status")
        return self


class ControlDefinition(StrictModel):
    control_id: Identifier
    version: int = Field(ge=1)
    title: str = Field(min_length=1)
    profiles: frozenset[Identifier]
    supported_os: frozenset[Identifier]
    risk: Risk
    requires_root: bool
    rollback_supported: bool
    dependencies: frozenset[Identifier] = frozenset()
    conflicts: frozenset[Identifier] = frozenset()

    @model_validator(mode="after")
    def check_self_reference(self) -> "ControlDefinition":
        if self.control_id in self.dependencies | self.conflicts:
            raise ValueError("control cannot depend/conflict with itself")
        if self.dependencies & self.conflicts:
            raise ValueError("dependencies and conflicts overlap")
        return self


class Inventory(StrictModel):
    execution_id: UUID
    server_id: UUID
    collected_at: datetime
    distribution: Identifier
    os_version: str
    architecture: Identifier
    kernel: str
    virtualization: str
    services: tuple[str, ...] = ()
    listening_ports: tuple[int, ...] = ()
    unknown_reasons: Mapping[str, str] = Field(default_factory=dict)
    signature: Signature

    @field_validator('unknown_reasons', mode="after")
    @classmethod
    def freeze_payload(cls, value: Mapping[str, Any]) -> Mapping[str, Any]:
        return _freeze_json(value)

    @field_serializer('unknown_reasons')
    def serialize_payload(self, value: Mapping[str, Any]) -> dict[str, Any]:
        return _thaw_json(value)

    @field_validator("collected_at")
    @classmethod
    def require_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamp must be timezone-aware")
        if value.utcoffset().total_seconds() != 0:
            raise ValueError("Timestamp must be UTC")
        return value.astimezone(timezone.utc)

    @field_validator("listening_ports")
    @classmethod
    def valid_ports(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        if any(port < 1 or port > 65535 for port in value):
            raise ValueError("Port outside valid range")
        return value


class TransactionResult(StrictModel):
    execution_id: UUID
    control_id: Identifier
    status: ExecutionStatus
    verified: bool
    backup_id: UUID | None = None
    evidence_ids: tuple[UUID, ...] = ()
    error: ErrorDetail | None = None

    @model_validator(mode="after")
    def verified_success(self) -> "TransactionResult":
        if self.status == ExecutionStatus.SUCCESS and not self.verified:
            raise ValueError("success requires verified final state")
        return self
