from companies.labs.sectors.validation.response45.relatorio import observation


def test_absent_stimulus_is_inconclusive_even_if_component_passed():
    row = {"id": "5", "testes": ["tests/example.py::test_example"]}
    data = {"tests": {("tests.example", "test_example"): [True]}, "fixtures": {}}
    data["api"] = data["final"] = {
        "rows": 100,
        "checks": {"health": True, "authenticated_data": True},
    }
    assert observation(row, data)["resultado"] == "inconclusivo"


def test_simulation_alone_cannot_pass_unmeasured_response_contract():
    row = {"id": "R1", "testes": ["tests/example.py::test_example"]}
    data = {"tests": {}, "fixtures": {}, "response": {"R1": {"simulacao": True}}}
    data["api"] = data["final"] = {
        "rows": 100,
        "checks": {"health": True, "authenticated_data": True},
    }
    assert observation(row, data)["resultado"] == "inconclusivo"


def test_cli_report_requires_all_phase_steps_even_if_recorded_steps_pass(tmp_path):
    import json
    from pathlib import Path
    from companies.labs.sectors.validation.response45.relatorio import report

    source = Path(__file__).resolve().parents[2] / "docs/qualifications/response45-debian13"
    for path in source.iterdir():
        if path.name not in {"gui.json", "ativo"}:
            (tmp_path / path.name).symlink_to(path)
    phase = tmp_path / "ativo"
    phase.mkdir()
    for path in (source / "ativo").iterdir():
        if path.name != "fase.json":
            (phase / path.name).symlink_to(path)
    manifest = json.loads((source / "ativo/fase.json").read_text())
    manifest["etapas"].pop("api-final.json")
    (phase / "fase.json").write_text(json.dumps(manifest))
    checks = report(tmp_path, cli_only=True)["verificacoes"]
    assert "sessao_grafica" not in checks
    assert checks["etapas_sem_erro"] is False


def test_api_scenario_requires_positive_authorized_request():
    row = {"id": "17", "testes": []}
    fixture = {"rows": 100, "anonymous_status": 401, "checks": {"anonymous_denied": True}}
    data = {"tests": {}, "fixtures": {}, "api": fixture, "final": fixture}
    assert observation(row, data)["resultado"] == "inconclusivo"
