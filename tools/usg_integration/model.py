"""Versioned provenance and exact scanner outcomes."""

from dataclasses import dataclass, asdict
import hashlib
import json

RESULTS = frozenset(
    "pass fail error unknown notchecked notapplicable notselected informational fixed".split()
)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Provenance:
    target: str
    os_version: str
    architecture: str
    usg_version: str
    benchmark: str
    profile: str
    tailoring_sha256: str
    origin: str = "imported_unverified"

    def __post_init__(self):
        if not all(isinstance(v, str) and v for v in asdict(self).values()):
            raise ValueError("Missing provenance: use unknown explicitly")
        if self.origin not in {"simulation", "imported_unverified"}:
            raise ValueError("Import cannot grant qualification")

    def document(self):
        return asdict(self)
