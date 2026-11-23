import json

import pytest

from fleet_report import document, export


def test_export_without_collection(tmp_path):
    doc = document("<grupo>", [], [dict(time="2026-01-01T12:00:00Z", phase="before",
                   run_id="r", checks=[dict(name="API", passed=False)])], [], ["DNS", "API"])
    path = tmp_path / "output"
    export(doc, path)
    html = (path / "manutencao.html").read_text()
    data = json.loads((path / "manutencao.json").read_text())
    assert data["report_id"] in html
    assert "Falhou" in html and "Sem resultado" in html
    assert [c["status"] for c in data["rounds"][0]["checks"]] == ["failed", "no_result"]
    assert "&lt;grupo&gt;" in html and "<grupo>" not in html
    with pytest.raises(FileExistsError):
        export(doc, path)
