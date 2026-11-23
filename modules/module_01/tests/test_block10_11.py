"""SG01 only: untrusted Lynis presentation and read-only E2E."""
import json
from pathlib import Path
import pytest
from modules.module_01.adapters.lynis_json import load_lynis
from modules.module_01.cli.main import run
from modules.module_01.models.lynis import LynisDataError

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures/lynis.json"

def test_fixture_unavailable():
    data = load_lynis(FIXTURE, simulated=True)
    assert data.index is None
    assert data.origin == "simulated"

@pytest.mark.parametrize("change", [
    {"hardening_index": True, "index_status": "reported"},
    {"hardening_index": 101, "index_status": "reported"},
    {"hardening_index": 62},
    {"origin": "external_unverified"},
    {"warnings": -1},
    {"suggestions": False},
    {"schema_version": "other"},
    {"lynis_version": "bad\nvalue"},
])
def test_invalid_snapshot(tmp_path, change):
    data = json.loads(FIXTURE.read_text())
    data.update(change)
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(data))
    with pytest.raises(LynisDataError):
        load_lynis(path, simulated=True)

def test_duplicate_key_rejected(tmp_path):
    path = tmp_path / "dup.json"
    path.write_text(FIXTURE.read_text().replace('"warnings": null', '"warnings": 1, "warnings": null'))
    with pytest.raises(LynisDataError):
        load_lynis(path, simulated=True)

def test_symlink_rejected(tmp_path):
    path = tmp_path / "link.json"
    path.symlink_to(FIXTURE)
    with pytest.raises(LynisDataError):
        load_lynis(path)

def test_large_file_rejected(tmp_path):
    path = tmp_path / "large.json"
    path.write_text(" " * 33000)
    with pytest.raises(LynisDataError):
        load_lynis(path)

def test_lynis_cli(capsys):
    assert run(["--lynis-only", "--no-color"]) == 0
    assert "SIMULATED" in capsys.readouterr().out

def test_e2e_smoke(capsys):
    assert run(["--read-only-e2e", "--no-color"]) == 0
    result = capsys.readouterr().out
    assert "SG01_READONLY_E2E=PASS" in result
    assert "NOT E2E HOMOLOGATED" in result

def test_external_reported_not_authenticated(tmp_path, capsys):
    data = json.loads(FIXTURE.read_text())
    data.update(origin="external_unverified", hardening_index=62, index_status="reported")
    path = tmp_path / "external.json"
    path.write_text(json.dumps(data))
    assert run(["--lynis-json", str(path), "--lynis-only", "--no-color"]) == 0
    result = capsys.readouterr().out
    assert "62/100" in result
    assert "NOT AUTHENTICATED" in result

def test_invalid_external_cli(tmp_path, capsys):
    path = tmp_path / "invalid.json"
    path.write_text("[]")
    assert run(["--lynis-json", str(path), "--read-only-e2e"]) == 2
    assert "Lynis data unavailable" in capsys.readouterr().err
