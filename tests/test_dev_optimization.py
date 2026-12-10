import hashlib
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest
from tools import dev_state, context_metrics, test_runner
from tools.project_intelligence import context, impact


def test_saas_context_includes_transitive_contracts_without_source_by_default():
    result=context('saas-cli')
    files={f['path'] for f in result['files']}
    assert {'tools/saas/storage.py','tools/saas/authentication.py','tools/saas/service.py','tools/saas/cli.py'}<=files
    assert all('source' not in f for f in result['files'])
    assert set(impact('tools/saas/storage.py')['affected'])=={'saas-storage','saas-auth','saas-tenants','saas-cli','saas-operations','saas-training','saas-training-web'}


@pytest.mark.parametrize('battery',[k for k in test_runner.BATTERIES if k!='full'])
def test_every_manual_battery_retains_security_guards(battery):
    selected,_=test_runner.selection([],battery=battery)
    assert set(test_runner.GUARDS)<=set(selected)


def test_saas_automatic_selection_covers_downstream_and_unknown_is_full():
    selected,_=test_runner.select(['tools/saas/models.py'])
    assert 'tests/saas' in selected and set(test_runner.GUARDS)<=set(selected)
    assert test_runner.select(['tools/saas/models.py','unknown.py'])[0]==[]


def fake_run(monkeypatch,tmp_path,junit,returncode):
    monkeypatch.setattr(test_runner,'ROOT',tmp_path)
    monkeypatch.setattr(dev_state,'checkout',lambda:dict(code_fingerprint='same',head='test'))
    def execute(command,**kwargs):
        Path(next(a.split('=',1)[1] for a in command if a.startswith('--junitxml='))).write_text(junit)
        kwargs['stdout'].write(b'complete log retained')
        return SimpleNamespace(returncode=returncode)
    monkeypatch.setattr(test_runner.subprocess,'run',execute)
    return test_runner.run([],tmp_path/'run',battery='auth')


def test_failed_xml_cannot_be_approved_even_with_success_exit(monkeypatch,tmp_path):
    result,_=fake_run(monkeypatch,tmp_path,'<testsuite><testcase name="bad"><failure/></testcase><testcase name="good"/></testsuite>',0)
    assert result['status']=='failed_or_inconclusive'


def test_skips_or_missing_xml_never_count_as_success(monkeypatch,tmp_path):
    result,_=fake_run(monkeypatch,tmp_path,'<testsuite><testcase><skipped/></testcase></testsuite>',0)
    assert result['status']=='failed_or_inconclusive' and result['counts']['passed']==0


def test_handoff_rechecks_evidence_and_flags_source_changes(monkeypatch,tmp_path):
    result,_=fake_run(monkeypatch,tmp_path,'<testsuite><testcase name="good"/></testsuite>',0)
    path=tmp_path/'run/summary.json'
    current=dict(code_fingerprint='different')
    assert dev_state.test_record(path,current)['code_matches'] is False
    (path.parent/'pytest.log').write_text('tampered')
    with pytest.raises(ValueError):dev_state.test_record(path,current)


def test_token_measurement_missing_cache_never_attempts_network(monkeypatch,tmp_path):
    monkeypatch.setenv('TIKTOKEN_CACHE_DIR',str(tmp_path/'empty'))
    monkeypatch.setattr(context_metrics.urllib.request,'urlopen',lambda *a,**k:pytest.fail('Unexpected network access'))
    encoding,reason=context_metrics.encoder(False)
    assert encoding is None and reason
    assert context_metrics.size('some source',None)==dict(utf8_bytes=11,tokens=None)


def test_status_checks_missing_or_changed_logs(monkeypatch,tmp_path):
    result,_=fake_run(monkeypatch,tmp_path,'<testsuite><testcase name="good"/></testsuite>',0)
    state=tmp_path/'state.json';state.write_text(json.dumps(dict(checkout=dict(code_fingerprint='same'),tests=[dict(summary=str(tmp_path/'run/summary.json'))])))
    monkeypatch.setattr(dev_state,'STATE',state)
    (tmp_path/'run/junit.xml').unlink()
    assert dev_state.inspect()['tests'][0]['status']=='unavailable_or_changed'


def test_refresh_records_missing_evidence_as_unavailable(monkeypatch,tmp_path):
    monkeypatch.setattr(dev_state,'checkout',lambda:dict(code_fingerprint='same',head='test'))
    result=dev_state.refresh([tmp_path/'missing.json'],tmp_path/'state.json')
    assert result['tests'][0]['status']=='unavailable_or_changed'
    assert result['tests'][0]['code_matches'] is False


def test_export_checkout_uses_current_bytes_without_git_and_rejects_unsafe_paths(tmp_path,monkeypatch):
    (tmp_path/'example.py').write_text('value=1')
    manifest=tmp_path/'release-manifest.json';manifest.write_text(json.dumps({'files':{'example.py':'original'}}))
    monkeypatch.setattr(dev_state.subprocess,'check_output',lambda *a,**k:pytest.fail('Git must not be required for export'))
    first=dev_state.checkout(tmp_path);assert first['head'].startswith('export:')
    (tmp_path/'example.py').write_text('value=2')
    assert dev_state.checkout(tmp_path)['code_fingerprint']!=first['code_fingerprint']
    manifest.write_text(json.dumps({'files':{'../outside.py':'bad'}}))
    with pytest.raises(ValueError):dev_state.checkout(tmp_path)
