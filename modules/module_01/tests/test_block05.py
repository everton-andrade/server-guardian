"""History schema, provenance and hostile input handling."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from modules.module_01.adapters.history_json import load_history
from modules.module_01.cli.main import run
from modules.module_01.models.history import History, HistoryDataError

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "history.json"


def sample() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_history_demo(capsys: pytest.CaptureFixture[str]) -> None:
    assert len(load_history(FIXTURE, simulated=True).operations) == 3
    assert run(["--history-only", "--no-color"]) == 0
    output = capsys.readouterr().out
    assert "SIMULATED OPERATION HISTORY" in output
    assert "running" in output
    assert "(reported)" in output


@pytest.mark.parametrize("mutation", [
    lambda p: p.update(source="verified"),
    lambda p: p.update(schema_version="sg01.history.v2"),
    lambda p: p["operations"][0].update(state="success"),
    lambda p: p["operations"][0].update(progress=99),
    lambda p: p["operations"][1].update(progress=100),
    lambda p: p["operations"][1].update(progress=True),
    lambda p: p["operations"][1].update(timestamp="2026-11-17"),
    lambda p: p["operations"][0].update(description="\x1b[31m"),
    lambda p: p["operations"].append(p["operations"][0]),
    lambda p: p.update(secret="not allowed"),
    lambda p: p.update(operations=[{}] * 101),
])
def test_reject_invalid(mutation: object) -> None:
    payload = sample()
    mutation(payload)
    with pytest.raises(HistoryDataError):
        History.parse(payload, simulated=True)


def test_external_unverified(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    payload = sample()
    payload["source"] = "external_unverified"
    path = tmp_path / "external.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert run(["--history-json", str(path), "--history-only", "--no-color"]) == 0
    assert "AUTHENTICITY NOT VERIFIED" in capsys.readouterr().out


def test_symlink_and_oversize(tmp_path: Path) -> None:
    link = tmp_path / "link.json"
    link.symlink_to(FIXTURE)
    with pytest.raises(HistoryDataError):
        load_history(link)
    large = tmp_path / "large.json"
    large.write_bytes(b" " * (128 * 1024 + 1))
    with pytest.raises(HistoryDataError, match="size limit"):
        load_history(large)


def test_duplicate_keys(tmp_path: Path) -> None:
    path = tmp_path / "duplicate.json"
    path.write_text('{"a":1,"a":2}', encoding="utf-8")
    with pytest.raises(HistoryDataError, match="Duplicate"):
        load_history(path)


def test_malformed_json(tmp_path: Path) -> None:
    path = tmp_path / "invalid.json"
    path.write_text('{"a":NaN}', encoding="utf-8")
    with pytest.raises(HistoryDataError):
        load_history(path)
