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
