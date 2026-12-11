from companies.labs.sectors.validation.hardware.__main__ import Trial, save
from companies.labs.sectors.validation.hardware.devices import DEVICES, marker, marker_visible
import hashlib
import json
import pytest


def test_media_requires_exact_marker():
    inventory = {"blocos": {"sr1": hashlib.sha256(marker("dvd")).hexdigest()}}
    assert marker_visible(inventory, "dvd")
    assert not marker_visible(inventory, "cd")


def test_device_catalog_excludes_management_and_boot():
    assert len({dev.key for dev in DEVICES}) == len(DEVICES)
    assert all(dev.args.get("netdev") != "gestao" for dev in DEVICES)
    assert all(dev.args.get("drive") in (None, "flash") for dev in DEVICES)


def test_access_failure_never_labels_case_recovered(tmp_path, monkeypatch):
    report = {"estado": "Em andamento", "casos": []}
    trial = Trial(None, None, None, tmp_path, report, tmp_path)
    def unavailable(predicate):
        raise RuntimeError("API indisponível")
    monkeypatch.setattr(trial, "observe", unavailable)
    removed = []
    with pytest.raises(RuntimeError, match="API"):
        trial.cycle("Rede", bool, lambda: removed.append(True), lambda: None)
    assert not removed
    assert json.loads((tmp_path / "resultado.json").read_text())["casos"][0]["resultado"] == "Inconclusivo"
    assert "Consulta sem credencial bloqueada" not in (tmp_path / "relatorio.html").read_text()


def test_customer_report_requires_all_three_positive_controls(tmp_path):
    phase = {"api": {"anonymous_status": 401, "invalid_status": 401, "checks": {"authenticated_data": True}}}
    phases = dict.fromkeys(("antes", "falha", "restaurado"), phase)
    report = {"estado": "Concluída", "casos": [{"titulo": "Rede", "resultado": "Recuperada", "fases": phases}]}
    save(tmp_path, report)
    assert "Consulta sem credencial bloqueada" in (tmp_path / "relatorio.html").read_text()
    phases["falha"] = {"api": {**phase["api"], "checks": {"authenticated_data": False}}}
    save(tmp_path, report)
    assert "Consulta sem credencial bloqueada" not in (tmp_path / "relatorio.html").read_text()


def test_access_requires_complete_checks(tmp_path, monkeypatch):
    trial = Trial(None, None, None, tmp_path, {}, tmp_path)
    monkeypatch.setattr(trial, "ssh", lambda cmd: 'tester\n{"rows":100,"checks":{},"anonymous_status":401,"invalid_status":401}')
    monkeypatch.setattr("shutil.disk_usage", lambda _: type("Usage", (), {"free": 1024**3})())
    with pytest.raises(RuntimeError, match="API"):
        trial.check_access()
