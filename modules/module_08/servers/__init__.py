"""Server licensing ledger (no operational authorization)."""

from .registry import (
    RegistryResult,
    RegistryStatus,
    list_registered_servers,
    register_server,
    remove_server,
)

__all__ = [
    "RegistryResult", "RegistryStatus", "list_registered_servers",
    "register_server", "remove_server",
]
