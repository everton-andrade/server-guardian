"""Fail-closed APT preflight, not an install endpoint.

Official repository origin cannot be inferred solely from apt-cache policy;
trusted source metadata must be validated by a separate M00 component.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


class InstallationDenied(ValueError):
    """Cannot proceed without verified package provenance and authorization."""


@dataclass(frozen=True)
class InstallGate:
    package: str
    operation: str
    consent: bool
    signed_authorization_verified: bool
    replay_claimed: bool
    official_repository_verified: bool
    package_available: bool


def authorize_install(gate: InstallGate) -> tuple[str, ...]:
    """Return a fixed argv only after all M00 security gates are proven.

    This function never calls subprocess and never grants privilege.
    """
    if type(gate) is not InstallGate:
        raise InstallationDenied('Invalid installation gate')
    if gate.package != 'lynis' or gate.operation != 'package.install.lynis':
        raise InstallationDenied('Package operation not allowlisted')
    checks = (gate.consent, gate.signed_authorization_verified,
              gate.replay_claimed, gate.official_repository_verified,
              gate.package_available)
    if any(type(value) is not bool or not value for value in checks):
        raise InstallationDenied('Missing security precondition')
    return ('/usr/bin/apt-get', 'install', '-y', '--no-install-recommends',
            '--', 'lynis')
