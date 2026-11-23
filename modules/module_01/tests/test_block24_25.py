"""SG02 public inventory adapter and read-only E2E preflight regression tests."""
from __future__ import annotations
import json
from dataclasses import replace
from pathlib import Path
from rich.console import Console
from modules.module_01.adapters.native_sources import NativeSources
from modules.module_01.cli.application import run
from modules.module_01.models.live_readiness import ReadinessService
from modules.module_01.views.live_readiness import print_live_readiness
from modules.module_01.models.inventory import InventoryDataError
from modules.module_01.adapters.sg07_analysis import SG07AnalysisError
import pytest

FIXTURES = Path(__file__).resolve().parents[1] / 'fixtures'

def test_preflight_missing_sources(capsys):
    assert run(['--live-preflight', '--no-color']) == 0
    output = capsys.readouterr().out
    assert 'E2E_HOMOLOGATION=BLOCKED' in output
    assert 'SG02 inventory JSON not supplied' in output

def test_native_sg02_inventory_from_public_fixture(capsys):
    path = FIXTURES / 'inventory.json'
    assert run(['--live-preflight', '--inventory-json', str(path), '--no-color']) == 0
    output = capsys.readouterr().out
    assert 'REPORTED COMPLETE (unverified)' in output
    assert 'SG07 analysis JSON not supplied' in output

def test_provisional_sg07_is_not_authentication(capsys):
    path = FIXTURES / 'sg07_analysis_demo.json'
    assert run(['--live-preflight', '--sg07-analysis-json', str(path), '--no-color']) == 0
    assert 'Independent signed evidence-chain' in capsys.readouterr().out

def test_all_inputs_still_blocked(capsys):
    assert run(['--live-preflight', '--inventory-json', str(FIXTURES/'inventory.json'),
                '--sg07-analysis-json', str(FIXTURES/'sg07_analysis_demo.json'),
                '--no-color']) == 0
    output = capsys.readouterr().out
    assert 'E2E_HOMOLOGATION=BLOCKED' in output
    assert 'Authorized execution and rollback not proven' in output

def test_bad_inventory_rejected(tmp_path):
    path = tmp_path/'invalid.json';path.write_text('{"schema_version": "99"}')
    assert run(['--live-preflight', '--inventory-json', str(path)]) == 2

def test_bad_sg07_rejected(tmp_path):
    path = tmp_path/'invalid.json';path.write_text('{"archive_integrity": "PASS"}')
    assert run(['--live-preflight', '--sg07-analysis-json', str(path)]) == 2

def test_symlink_rejected(tmp_path):
    link = tmp_path/'link.json';link.symlink_to(FIXTURES/'inventory.json')
    with pytest.raises(InventoryDataError):
        NativeSources().load(link, None)

def test_input_service_never_marks_ready():
    inputs = NativeSources().load(FIXTURES/'inventory.json', FIXTURES/'sg07_analysis_demo.json')
    result = ReadinessService().assess(inputs.inventory, inputs.analysis)
    assert not result.ready
    assert len(result.blockers) >= 3

def test_missing_fields_not_success(tmp_path):
    payload = json.loads((FIXTURES/'inventory.json').read_text())
    payload['observations']['kernel']['value'] = None
    payload['observations']['kernel']['status'] = 'unavailable'
    path=tmp_path/'partial.json';path.write_text(json.dumps(payload))
    result=NativeSources().load(path, None)
    report=ReadinessService().assess(result.inventory, result.analysis)
    assert not report.sg02_complete

def test_render_has_no_trust_claim(capsys):
    report=ReadinessService().assess(None,None)
    print_live_readiness(report, Console(no_color=True, width=100))
    assert 'independent verification required' in capsys.readouterr().out
