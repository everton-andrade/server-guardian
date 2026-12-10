"""Provisional read-only adapter; module 02 will replace it."""
from __future__ import annotations

import json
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
    from .access_diagnostics import observe as access_diagnostics
    from .integrity_diagnostics import observe as integrity_diagnostics
    from .listener_diagnostics import observe as listener_diagnostics
    from .maintenance import observe as maintenance, security_configuration
    event_state = os.environ.get('SG_SECURITY_EVENTS_STATE')
    inventory = {
        **({'security_events': snapshot(event_state)} if event_state else {}),
        **({"fleet": observe(), "maintenance": maintenance(), "security_configuration": security_configuration(), "listener_diagnostics": listener_diagnostics(), "access_diagnostics": access_diagnostics(), "integrity_diagnostics": integrity_diagnostics()} if os.environ.get("SG_FLEET_INVENTORY") == "1" else {}),
        'distribution': release.get('ID', 'unknown'),
        'version': release.get('VERSION_ID', 'unknown'),
        'codename': release.get('VERSION_CODENAME', 'unknown'),
        'kernel': platform.release(),
        'architecture': platform.machine(),
        'hostname': platform.node(),
    }

    # Keep the established signed response limit; retain hashes when fleet lists are too large.
    if len(json.dumps(inventory).encode())>48000:
        for section in inventory.get('fleet',{}).values():
            if 'items' in section:
                section.pop('items');section['coverage']='digest_only_for_envelope_budget'
    events=inventory.get('security_events',{}).get('events',[])
    if len(json.dumps(inventory).encode())>48000 and events:
        import hashlib
        original=hashlib.sha256(json.dumps(events,sort_keys=True).encode()).hexdigest()
        count=len(events)
        while len(json.dumps(inventory).encode())>47000 and len(events)>1:events.pop(0)
        inventory['security_events']['transport_coverage']=dict(status='partial',omitted=count-len(events),original_count=count,original_sha256=original)
    return inventory
