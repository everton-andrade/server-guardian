"""Explicit platform boundaries for disposable hardening experiments."""

import os
import platform
from pathlib import Path


TRIAL_PLATFORMS = frozenset({("ubuntu", "24.04"), ("debian", "13")})


def require_trial_platform(release=None, uid=None):
    release = platform.freedesktop_os_release() if release is None else release
    uid = os.geteuid() if uid is None else uid
    identity = (release.get("ID"), release.get("VERSION_ID"))
    if uid != 0 or identity not in TRIAL_PLATFORMS:
        raise SystemExit("Root disposable Ubuntu 24.04 or Debian 13 lab required")
    return identity


def postgresql_permissions(root=Path("/etc/postgresql")):
    """Discover installed Debian-family clusters; never assume PostgreSQL 16."""
    root = Path(root)
    if root.is_symlink() or any(p.is_symlink() for p in root.parents):
        raise ValueError("PostgreSQL parent symlink refused")
    targets = {}
    for version in sorted(root.glob("*")):
        if not version.name.isdecimal():
            continue
        if version.is_symlink():
            raise ValueError("PostgreSQL version symlink refused")
        for cluster in sorted(version.glob("*")):
            if cluster.is_symlink():
                raise ValueError("PostgreSQL cluster symlink refused")
            if not cluster.is_dir():
                continue
            for name in ("start.conf", "pg_ctl.conf", "postgresql.conf"):
                path = cluster / name
                if path.is_symlink() or not path.is_file():
                    raise ValueError("Incomplete or linked PostgreSQL cluster")
                # A tighter native mode must never be relaxed by this trial.
                targets[str(path)] = (path.stat().st_mode & 0o777) & 0o640
    if not targets:
        raise ValueError("No installed PostgreSQL cluster; nothing qualified")
    return targets
