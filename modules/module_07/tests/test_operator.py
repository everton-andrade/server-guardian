"""Operator acceptance checks: synthetic end-to-end and fail-closed readiness."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from modules.module_07 import operator


def test_replay_end_to_end(tmp_path: Path, capsys: object) -> None:
    output = tmp_path / "replay"
    code = operator.main(["replay", "--output", str(output),
                          "--server-id", str(uuid4())])
    assert code == 0
    assert (output / "before" / "baseline.html").is_file()
    assert (output / "after" / "report_dat.original").is_file()
    assert (output / "benchmark-export" / "manifest.json").is_file()
    result = json.loads((output / "comparison.json").read_text())
    assert result["benchmark"]["hardening_index_delta"] == 20
    assert result["benchmark"]["regression_status"] == "DETECTED"
    assert operator.main(["verify", "--archive", str(output / "before")]) == 0
    assert operator.main(["verify", "--archive", str(output / "after")]) == 0


def test_replay_never_overwrites(tmp_path: Path) -> None:
    output = tmp_path / "replay"
    arguments = ["replay", "--output", str(output), "--server-id", str(uuid4())]
    assert operator.main(arguments) == 0
    original = (output / "comparison.json").read_bytes()
    assert operator.main(arguments) == 2
    assert (output / "comparison.json").read_bytes() == original


def test_tamper_is_detected(tmp_path: Path) -> None:
    output = tmp_path / "replay"
    assert operator.main(["replay", "--output", str(output),
                          "--server-id", str(uuid4())]) == 0
    archive = output / "before"
    (archive / "lynis_log.original").write_bytes(b"modified")
    assert operator.main(["verify", "--archive", str(archive)]) == 2


def test_readiness_does_not_write(tmp_path: Path, monkeypatch: object) -> None:
    assert operator.main(["readiness"]) == 3
    assert operator._readiness()["installation_status"] == (
        "installation_authorization_unavailable"
    )


def test_import_offline_is_explicit(tmp_path: Path) -> None:
    fixtures = Path(operator.__file__).parent / "tests" / "fixtures"
    log = tmp_path / "log"
    log.write_text("synthetic")
    target = tmp_path / "imported"
    result = operator._import(fixtures / "lynis_before.dat", log,
                              target, str(uuid4()))
    assert result["status"] == "OFFLINE_UNVERIFIED"
    assert result["hardening_index"] == 62
    assert operator._verify(target)["status"] == "PASS"


def test_comparison_rejects_cross_machine(tmp_path: Path) -> None:
    fixtures = Path(operator.__file__).parent / "tests" / "fixtures"
    log = tmp_path / "log"
    log.write_text("synthetic")
    a, b = tmp_path / "a", tmp_path / "b"
    operator._import(fixtures / "lynis_before.dat", log, a, str(uuid4()))
    operator._import(fixtures / "lynis_after.dat", log, b, str(uuid4()))
    assert operator.main(["compare", "--before", str(a / "baseline.json"),
                          "--after", str(b / "baseline.json"),
                          "--output", str(tmp_path / "comparison.json")]) == 2
    assert not (tmp_path / "comparison.json").exists()
