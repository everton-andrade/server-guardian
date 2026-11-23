"""Approved declarative controls built on the SG00 metadata contract."""
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from p2_signed_policy import canonical
from sg00_control_registry import Registry
from sg00_hardening_contract import CONTROL_FIELDS, ContractError, load_control
from sg00_sysctl_policy import unique_object

EXTRA = {"version", "family", "parameter", "desired", "scope", "editions",
         "conditions", "supported_versions", "rationale"}
DIRECTORY = Path(__file__).resolve().parent / "controls"
if not DIRECTORY.is_dir():
    DIRECTORY = Path(__file__).resolve().parents[1] / "controls"


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


@dataclass(frozen=True)
class Control:
    _body: bytes

    @property
    def declaration(self):
        return json.loads(self._body)

    @property
    def id(self):
        return self.declaration["control_id"]

    @property
    def hash(self):
        return digest(self.declaration)

    @property
    def parameter(self):
        return self.declaration["parameter"]

    @property
    def desired(self):
        return self.declaration["desired"]

    def binding(self, plan_hash, expected="any"):
        if not re.fullmatch("[0-9a-f]{64}", plan_hash):
            raise ContractError("Invalid plan hash")
        return f'{self.id}@{self.declaration["version"]}:{self.hash}:{plan_hash}:{expected}'

    def applicable(self, release):
        return release.get("VERSION_ID") in self.declaration["supported_versions"].get(release.get("ID"), [])


def load(document):
    if not isinstance(document, dict) or set(document) != CONTROL_FIELDS | EXTRA:
        raise ContractError("Unknown or missing contribution fields")
    spec = load_control({k: document[k] for k in CONTROL_FIELDS})
    if (spec.module_id != "03" or document["family"] != "sysctl" or document["scope"] not in ("runtime", "persistent")
            or type(document["desired"]) is not int or not -2147483648 <= document["desired"] <= 2147483647
            or type(document["parameter"]) is not str
            or not re.fullmatch(r"(kernel|fs|net)\.[a-z0-9_]+(?:\.[a-z0-9_]+)*", document["parameter"])
            or spec.resource != "sysctl." + document["parameter"]
            or spec.privilege != "root_broker" or not spec.reversible or not spec.requires_backup):
        raise ContractError("Unsupported execution declaration")
    if type(document["version"]) is not str or len(document["version"]) > 32 or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", document["version"]):
        raise ContractError("Expected a semantic control version")
    if document["conditions"] != ["integer_parameter"]:
        raise ContractError("Unsupported precondition")
    if document["editions"] not in (["free", "paid"], ["paid"]):
        raise ContractError("Invalid edition policy")
    versions = document["supported_versions"]
    if not isinstance(versions, dict) or set(versions) != set(spec.supported_distributions):
        raise ContractError("Distribution version coverage mismatch")
    for values in versions.values():
        if (not isinstance(values, list) or not values
                or any(type(v) is not str or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", v) for v in values)
                or len(values) != len(set(values))):
            raise ContractError("Invalid OS version coverage")
    if type(document["rationale"]) is not str or not 4 <= len(document["rationale"]) <= 1000:
        raise ContractError("Explain purpose and compatibility risks")
    return Control(canonical(document))


class Catalog:
    def __init__(self, directory=DIRECTORY):
        files = sorted(Path(directory).glob("SG-*.json"))
        if len(files) > 500 or any(p.is_symlink() or p.stat().st_size > 32000 for p in files):
            raise ContractError("Unsafe catalog file or size")
        self.controls = tuple(load(json.loads(p.read_text(), object_pairs_hook=unique_object)) for p in files)
        if any(p.name != c.id+".json" for p,c in zip(files,self.controls)):
            raise ContractError("Control filename must match its ID")
        if not self.controls:
            raise ContractError("Empty control catalog")
        self.metadata = Registry(tuple(load_control({k: c.declaration[k] for k in CONTROL_FIELDS})
                                       for c in self.controls))
        ids = [c.id for c in self.controls]
        resources = [c.parameter for c in self.controls]
        if len(ids) != len(set(ids)) or len(resources) != len(set(resources)):
            raise ContractError("Duplicate control ID or resource")

    def lookup(self, control_id):
        for control in self.controls:
            if control.id == control_id:
                return control
        raise ContractError("Control not installed")
