"""Public read-only commercial adapter for a future Controller bridge."""

from .controller import (
    EntitlementResult,
    EntitlementStatus,
    validate_entitlement,
)

__all__ = ["EntitlementResult", "EntitlementStatus", "validate_entitlement"]
