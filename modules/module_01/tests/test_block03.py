"""Block 03 schema, output and malicious-input regressions."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from rich.console import Console

from modules.module_01.adapters.security_json import load_security
from modules.module_01.cli.main import run
from modules.module_01.models.security import SecurityDataError, SecuritySnapshot
from modules.module_01.views.security import print_security

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "security.json"


def sample() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_fixture_and_counts() -> None:
    data = load_security(FIXTURE, simulated=True)
    assert data.counts() == {"critical": 0, "high": 1, "medium": 0, "low": 0}
    console = Console(record=True, width=115)
    print_security(data, console)
    out = console.export_text()
    assert "SIMULATED SECURITY DATA" in out
    assert "Not available" in out
    assert "INCONCLUSIVE" in out


def test_cli_security_only(capsys: pytest.CaptureFixture[str]) -> None:
    assert run(["--security-only", "--no-color"]) == 0
    assert "DEMO-001" in capsys.readouterr().out


@pytest.mark.parametrize("mutate", [
    lambda p: p.update(source="verified"),
    lambda p: p.update(schema_version="sg01.security.v2"),
    lambda p: p["hardening_index"].update(value=70),
    lambda p: p["hardening_index"].update(status="reported", value=True),
    lambda p: p["hardening_index"].update(status="reported", value=101),
    lambda p: p["findings"][0].update(status="success"),
    lambda p: p["findings"][0].update(severity="urgent"),
    lambda p: p["findings"][0].update(summary="bad\x1b[31m"),
    lambda p: p["findings"].append(p["findings"][0]),
    lambda p: p.update(extra="unexpected"),
    lambda p: p.update(findings="invalid"),
])
def test_invalid_payload(mutate: object) -> None:
    payload = sample()
    mutate(payload)
    with pytest.raises(SecurityDataError):
        SecuritySnapshot.parse(payload, simulated=True)


def test_external_unverified(tmp_path: Path) -> None:
    payload = sample()
    payload["source"] = "external_unverified"
    path = tmp_path / "external.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    data = load_security(path)
    console = Console(record=True, width=120)
    print_security(data, console)
    assert "AUTHENTICITY NOT VERIFIED" in console.export_text()


def test_external_rejects_simulated_claim(tmp_path: Path) -> None:
    path = tmp_path / "external.json"
    path.write_bytes(FIXTURE.read_bytes())
    assert run(["--security-json", str(path), "--security-only"]) == 2


def test_duplicate_json_keys(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.json"
    path.write_text('{"source":"simulated","source":"simulated"}', encoding="utf-8")
    with pytest.raises(SecurityDataError, match="Duplicate"):
        load_security(path)


def test_symlink_and_size(tmp_path: Path) -> None:
    link = tmp_path / "link.json"
    link.symlink_to(FIXTURE)
    with pytest.raises(SecurityDataError):
        load_security(link)
    oversize = tmp_path / "large.json"
    oversize.write_bytes(b" " * (128 * 1024 + 1))
    with pytest.raises(SecurityDataError, match="size limit"):
        load_security(oversize)


def test_valid_reported_index() -> None:
    payload = sample()
    payload["hardening_index"] = {"status": "reported", "value": 78}
    data = SecuritySnapshot.parse(payload, simulated=True)
    assert data.index == 78
