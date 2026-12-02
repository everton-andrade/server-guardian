"""Provisional read-only adapter; module 02 will replace it."""
from __future__ import annotations

import os
import platform
from .fleet_inventory import observe
from pathlib import Path


def os_release(path: Path = Path('/etc/os-release')) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if '=' not in line or line.lstrip().startswith('#'):
            continue
        key, raw = line.split('=', 1)
        value = raw.strip().strip('"').strip("'")
        if key in ('ID', 'VERSION_ID', 'VERSION_CODENAME', 'PRETTY_NAME'):
            result[key] = value
    return result


def collect() -> dict:
    release = os_release()
    from .event_sensor import snapshot
    event_state = os.environ.get('SG_SECURITY_EVENTS_STATE')
    return {
        **({'security_events': snapshot(event_state)} if event_state else {}),
        **({"fleet": observe()} if os.environ.get("SG_FLEET_INVENTORY") == "1" else {}),
        'distribution': release.get('ID', 'unknown'),
        'version': release.get('VERSION_ID', 'unknown'),
        'codename': release.get('VERSION_CODENAME', 'unknown'),
        'kernel': platform.release(),
        'architecture': platform.machine(),
        'hostname': platform.node(),
    }
