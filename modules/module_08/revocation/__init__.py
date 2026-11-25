"""Read-only signed revocation evaluation."""

from .check import RevocationResult, RevocationStatus, check_revocation

__all__ = ["RevocationResult", "RevocationStatus", "check_revocation"]
