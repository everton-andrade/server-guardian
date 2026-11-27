"""Concise summary and negative validation tests."""

from modules.module_02 import validation


def test_quick_summary(monkeypatch, capsys) -> None:
    monkeypatch.setattr(validation, "_run", lambda *_: True)
    monkeypatch.setattr("sys.argv", ["validation"])
    assert validation.main() == 0
    assert capsys.readouterr().out.splitlines()[-1] == (
        "SG02_VALIDATION=PASS passed=2/2 mode=quick")


def test_failed_check(monkeypatch, capsys) -> None:
    monkeypatch.setattr(validation, "_run", lambda name, *_: name != "pytest")
    monkeypatch.setattr("sys.argv", ["validation", "--full"])
    assert validation.main() == 1
    assert capsys.readouterr().out.splitlines()[-1] == (
        "SG02_VALIDATION=FAIL passed=3/4 mode=full")
