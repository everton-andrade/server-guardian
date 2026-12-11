from companies.labs.sectors.validation.referencias import avaliar
from companies.pentest.api import reference_catalog
import subprocess


def test_missing_fixture_does_not_pass_or_hide_independent_findings(monkeypatch):
    def missing():
        raise ValueError("invalid evidence")
    monkeypatch.setattr(avaliar, "probe", missing)
    for fn in ("isolation", "process", "ssh_policy", "credentials", "exposure"):
        monkeypatch.setattr(avaliar, fn, lambda: (False, {}))
    monkeypatch.setattr(avaliar, "check_http", lambda: (True, {"post":501}))
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess([],1))
    result = avaliar.evaluate("gui")
    assert set(result["resultados"]) == {r["id"] for r in reference_catalog()}
    assert result["resultados"]["PT-01"]["estado"] == "inconclusivo"
    assert result["resultados"]["PT-02"]["estado"] == "inconclusivo"
    assert result["resultados"]["EJ-01"]["estado"] == "achado"
    assert not result["ambiente_confirmado"]
