"""Bounded XCCDF 1.1/1.2 import; no HTML scraping or inferred pass."""

import hashlib
import xml.etree.ElementTree as ET
from .model import RESULTS

NAMESPACES = {
    "http://checklists.nist.gov/xccdf/1.2",
    "http://checklists.nist.gov/xccdf/1.1",
}
LIMIT = 32 * 1024 * 1024


def parse(raw, provenance):
    if not isinstance(raw, bytes) or not raw or len(raw) > LIMIT:
        raise ValueError("Empty or oversized XML")
    # Restrict encoding before parsing so UTF16 cannot bypass declaration checks.
    text = raw.decode("utf-8-sig")
    if "\x00" in text or "<!doctype" in text.lower() or "<!entity" in text.lower():
        raise ValueError("DTD/entities/alternate encodings prohibited")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ValueError("Malformed XML") from e
    results = [
        e
        for e in root.iter()
        if any(e.tag == "{" + n + "}TestResult" for n in NAMESPACES)
    ]
    if len(results) != 1:
        raise ValueError("Expected one supported XCCDF TestResult")
    result = results[0]
    ns = result.tag.split("}")[0] + "}"
    rules = []
    seen = set()
    for entry in result.findall(ns + "rule-result"):
        ident = entry.get("idref")
        outcomes = entry.findall(ns + "result")
        if not ident or ident in seen or len(outcomes) != 1:
            raise ValueError("Missing/duplicate rule or outcome")
        value = (outcomes[0].text or "").strip()
        if value not in RESULTS:
            raise ValueError("Unsupported scanner result")
        seen.add(ident)
        rules.append(dict(id=ident, result=value))
    if not rules:
        raise ValueError("No rule outcomes")
    targets = [e.text for e in result.findall(ns + "target")]
    profiles = [e.get("idref") for e in result.findall(ns + "profile")]
    if not targets or not profiles or not result.get("start-time"):
        raise ValueError("Incomplete XCCDF provenance")
    return dict(
        schema_version=1,
        scope=provenance.origin,
        provenance=provenance.document(),
        raw_sha256=hashlib.sha256(raw).hexdigest(),
        scanner_targets=targets,
        scanner_profiles=profiles,
        started_at=result.get("start-time"),
        finished_at=result.get("end-time"),
        rules=rules,
        qualification=False,
        provenance_binding="operator_asserted; XML target/profile retained separately",
    )
