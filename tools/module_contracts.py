"""Module 00 stage 14: interface contracts / adapter conformance only.

No imports from modules 01-07 and no OS changes. Real module adapters
must implement the approved interfaces in server_guardian_core.protocols.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


# Explicit assignment of ownership. Module 00 never owns feature logic.
MODULE_OWNERSHIP = {
    '01': ('presentation', 'reports'),
    '02': ('inventory',),
    '03': ('network', 'kernel', 'firewall'),
    '04': ('authentication', 'access'),
    '05': ('applications', 'services'),
    '06': ('auditing', 'integrity'),
    '07': ('scanner', 'benchmark'),
}

INTERFACES = {
    'transport': ('exchange',),
    'inventory': ('collect',),
    'control': ('audit', 'precheck', 'backup', 'apply', 'verify', 'rollback'),
    'transaction': ('execute',),
    'evidence': ('collect', 'verify'),
    'configuration': ('load',),
    'crypto': ('sign', 'verify'),
}


@dataclass(frozen=True)
class ContractCheck:
    component: str
    missing_methods: tuple[str, ...]

    @property
    def compliant(self) -> bool:
        return not self.missing_methods


def check_adapter(component: str, adapter: Any) -> ContractCheck:
    """Structural check only: methods are present and callable.

    Does not attest to safe behavior, signature validity, or semantics.
    Those require integration and negative tests for each actual adapter.
    """
    if component not in INTERFACES:
        raise ValueError('Unknown interface')
    missing = tuple(name for name in INTERFACES[component]
                    if not callable(getattr(adapter, name, None)))
    return ContractCheck(component, missing)


def verify_core_protocols() -> None:
    """Detect drift between our integration catalog and published contracts."""
    from server_guardian_core import protocols

    names = {
        'transport': 'TransportInterface',
        'inventory': 'InventoryInterface',
        'control': 'ControlInterface',
        'transaction': 'TransactionInterface',
        'evidence': 'EvidenceInterface',
        'configuration': 'ConfigurationInterface',
        'crypto': 'CryptoInterface',
    }
    for component, class_name in names.items():
        interface = getattr(protocols, class_name)
        declared = {name for name, value in vars(interface).items()
                    if callable(value) and not name.startswith('_')}
        expected = set(INTERFACES[component])
        if declared != expected:
            raise ValueError(f'Contract drift in {component}: {declared ^ expected}')
