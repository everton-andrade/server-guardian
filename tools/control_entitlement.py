"""Commercial eligibility through the existing SG08 implementation."""
import base64
import json
import os

from p2_signed_policy import Denied, _safe_file


def evaluate(config, server_id, registered, now=None):
    from modules.module_08.adapters.controller import validate_entitlement
    keys = {key: base64.b64decode(value, validate=True) for key, value in config["trusted_keys"].items()}
    return validate_entitlement(
        json.dumps(config["license"]).encode(), keys, operation="hardening", server_id=server_id,
        registered_server_ids=registered, installation_id=config["installation_id"],
        activation_document=json.dumps(config["activation"]).encode(),
        revocation_document=json.dumps(config["revocation"]).encode(), now=now,
    )


def require_entitlement(state, server_id):
    path = state / "commercial.json"
    try:
        _safe_file(path)
        config = json.loads(path.read_text())
        registered = config["assigned_servers"]
        if server_id not in registered:
            raise Denied("No seat assigned to this server")
        result = evaluate(config, server_id, registered)
        if not result.commercially_eligible or result.edition != "professional":
            raise Denied("Commercial eligibility denied: " + result.status.value)
    except ImportError as exc:
        raise Denied("Install SG08 runtime dependencies for paid controls") from exc
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise Denied("Commercial eligibility unavailable or denied") from exc
