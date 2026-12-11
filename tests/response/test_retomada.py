"""An ordinary responder can reauthenticate during a long qualification run."""
import json
import os
import stat

import pytest

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

spec = spec_from_file_location("retomada", Path(__file__).with_name("retomada.py"))
retomada = module_from_spec(spec)
spec.loader.exec_module(retomada)


def test_resume_with_new_login_after_session_ends(tmp_path, monkeypatch):
    state = tmp_path / "case"
    monkeypatch.setattr(retomada, "boot", lambda: "first")
    previous = os.umask(0o022)
    try:
        retomada.prepare(state)
    finally:
        os.umask(previous)
    for name in ("response/team.json", "private.json"):
        assert stat.S_IMODE((state / name).stat().st_mode) == 0o600
    private = json.loads((state / "private.json").read_text())
    accounts = retomada.accounts(state / "platform")
    accounts.auth.logout(private["token"])
    monkeypatch.setattr(retomada, "boot", lambda: "second")
    result = retomada.verify(state)
    assert result["novo_login"] is True
    assert all(result["checks"].values())
    private["responder_password"] = "incorrect"
    (state / "private.json").write_text(json.dumps(private))
    with pytest.raises(PermissionError):
        retomada.verify(state)
