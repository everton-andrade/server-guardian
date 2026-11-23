"""Conservative parser for APT's selected Lynis candidate (preflight only).

The policy output alone cannot establish Release-file authenticity: actual
installation MUST still use apt's trusted repository verification and the
broker's signed authorization and package allowlist.
"""
from __future__ import annotations

from dataclasses import dataclass
import re


class ProvenanceDenied(ValueError):
    """APT selection was ambiguous or not an approved distro repository."""


@dataclass(frozen=True)
class Candidate:
    version: str
    source_url: str
    origin: str
    suite: str
    component: str


OFFICIAL = {
    "ubuntu": (
        ("http://archive.ubuntu.com/ubuntu", "Ubuntu", "main"),
        ("http://security.ubuntu.com/ubuntu", "Ubuntu", "main"),
        ("http://ports.ubuntu.com/ubuntu-ports", "Ubuntu", "main"),
        ("https://archive.ubuntu.com/ubuntu", "Ubuntu", "main"),
        ("https://security.ubuntu.com/ubuntu", "Ubuntu", "main"),
        ("https://ports.ubuntu.com/ubuntu-ports", "Ubuntu", "main"),
        ("https://mirrors.edge.kernel.org/ubuntu", "Ubuntu", "main"),
    ),
    "debian": (
        ("http://deb.debian.org/debian", "Debian", "main"),
        ("https://deb.debian.org/debian", "Debian", "main"),
        ("http://security.debian.org/debian-security", "Debian", "main"),
        ("https://security.debian.org/debian-security", "Debian", "main"),
        ("http://deb.debian.org/debian-security", "Debian", "main"),
        ("https://deb.debian.org/debian-security", "Debian", "main"),
    ),
}
VERSION = re.compile(r"^[0-9][0-9A-Za-z.+:~\-]*$")


def _candidate_block(text: str) -> tuple[str, list[str]]:
    """Extract the exact selected candidate's version-table entry."""
    if not isinstance(text, str) or len(text) > 65536:
        raise ProvenanceDenied("Invalid APT policy output")
    candidate = re.search(r"(?m)^\s*Candidate:\s*(\S+)\s*$", text)
    if not candidate or not VERSION.fullmatch(candidate.group(1)):
        raise ProvenanceDenied("No usable APT candidate")
    version = candidate.group(1)
    rows = text.splitlines()
    matching: list[str] = []
    in_version = False
    for row in rows:
        version_header = re.match(r"^\s*(?:\*\*\*\s+)?(\S+)\s+(-?\d+)\s*$", row)
        if version_header:
            in_version = version_header.group(1) == version
            continue
        if in_version:
            matching.append(row.strip())
    if not matching:
        raise ProvenanceDenied("Candidate version not found")
    return version, matching


def _release_lines(global_policy: str, source: str) -> list[str]:
    """Find metadata for an exact package-file entry in global apt-cache policy."""
    if len(global_policy) > 256 * 1024:
        raise ProvenanceDenied("Global APT policy output too large")
    lines = global_policy.splitlines()
    results: list[str] = []
    for index, line in enumerate(lines):
        if re.fullmatch(r"\s*" + re.escape(source) + r"\s*", line):
            if index + 1 < len(lines):
                results.append(lines[index + 1].strip())
    return results


def verify_candidate(
    policy: str, distribution: str, codename: str,
    global_policy: str | None = None,
) -> Candidate:
    """Fail closed if any selected-candidate source is not an exact allowlist hit.

    This checks routing metadata, NOT cryptographic apt index authenticity.
    """
    if distribution not in OFFICIAL or not re.fullmatch(r"[a-z][a-z0-9]*", codename):
        raise ProvenanceDenied("Unsupported distribution")
    version, lines = _candidate_block(policy)
    sources: list[Candidate] = []
    for index, row in enumerate(lines):
        match = re.fullmatch(r"\d+ (https?://\S+) (\S+)/(\S+) (\S+) Packages", row)
        if not match:
            continue
        url, suite, component, architecture = match.groups()
        if not re.fullmatch(r"[a-z0-9]+", architecture):
            raise ProvenanceDenied("Invalid APT architecture")
        embedded = lines[index + 1] if index + 1 < len(lines) else ""
        if global_policy is not None:
            matches = _release_lines(global_policy, row)
            if len(matches) != 1:
                raise ProvenanceDenied("Missing or ambiguous global APT release metadata")
            release = matches[0]
            if embedded.startswith("release ") and embedded != release:
                raise ProvenanceDenied("APT policy metadata conflict")
        else:
            release = embedded
        if not release.startswith("release "):
            raise ProvenanceDenied("Missing APT release metadata")
        origin_match = re.search(r"(?:^|,)o=([^,]+)", release)
        label_match = re.search(r"(?:^|,)l=([^,]+)", release)
        suite_match = re.search(r"(?:^|,)n=([^,]+)", release)
        if not origin_match or not label_match or not suite_match:
            raise ProvenanceDenied("Incomplete APT release metadata")
        origin = origin_match.group(1)
        if suite_match.group(1) != codename or not suite.startswith(codename):
            raise ProvenanceDenied("APT candidate is for another release")
        official_urls = {record[0] for record in OFFICIAL[distribution]}
        allowed_components = ({"main", "universe", "restricted", "multiverse"}
                              if distribution == "ubuntu" else {"main"})
        if (url not in official_urls or component not in allowed_components
                or origin != ("Ubuntu" if distribution == "ubuntu" else "Debian")
                or label_match.group(1) != origin):
            raise ProvenanceDenied("APT candidate has unapproved source")
        sources.append(Candidate(version, url, origin, suite, component))
    if len(sources) != 1:
        raise ProvenanceDenied("Candidate provenance ambiguous or absent")
    return sources[0]
