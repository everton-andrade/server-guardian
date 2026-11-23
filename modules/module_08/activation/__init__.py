"""SG08 read-only verification and controlled local activation storage."""

from .manager import (
    ActivationResult,
    ActivationStatus,
    check_stored_activation,
    create_activation_request,
    get_or_create_installation_id,
    import_activation,
    verify_activation,
)

__all__ = [
    "ActivationResult", "ActivationStatus", "check_stored_activation",
    "create_activation_request", "get_or_create_installation_id",
    "import_activation", "verify_activation",
]
