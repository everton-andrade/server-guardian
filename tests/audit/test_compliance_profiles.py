import json
import pytest
from companies.audit.sectors.compliance.catalog import ORDER,inventory
from companies.audit.sectors.compliance.engine import evaluate,run_sequence


def snapshot():return dict(supported=True,findings=[dict(id='SG-03-KPTR',status='ok_observed',evidence={'persistence':'not_tested'}),dict(id='UPD-01',status='attention')])


def test_cis_imports_exact_selected_inventory_and_never_confuses_versions():
    c=inventory('cis-l2');assert len(c['requirements'])==343
    assert c['benchmark_version']=='1.0.0' and c['official_available_version']=='1.1.0'
    assert c['selection']=='l2_server inherits l1_server'
    assert all(set(r['levels'])&{'l1_server','l2_server'} for r in c['requirements'])
    result=evaluate('cis-l2',snapshot());assert result['status']=='partial'
    assert next(r for r in result['requirements'] if r['id']=='1.5.8')['assessment']=='partial_observation'
    assert 'CIS_VERSION_GAP' in {a['code'] for a in result['alerts']}


def test_failure_continues_without_turning_error_into_pass():
    seen=[]
    def broken(profile,data):
        seen.append(profile)
        if profile=='cis-l2':raise OSError('Secret information must not be in error report')
        return evaluate(profile,data)
    result=run_sequence(collect=snapshot,evaluator=broken)
    assert seen==list(ORDER) and len(result['profiles'])==6
    assert result['profiles'][0]['status']=='error' and result['profiles'][-1]['status']=='partial'
    assert 'Secret information' not in json.dumps(result)


def test_one_snapshot_and_canonical_order_even_when_subset_is_reversed():
    calls=[];events=[]
    result=run_sequence(['pci','cis-l2'],collect=lambda:calls.append(1) or snapshot(),on_progress=lambda *args:events.append(args))
    assert len(calls)==1 and result['order']==['cis-l2','pci'] and len(events)==4
    assert result['system_mutations']==0 and result['certified'] is False
    with pytest.raises(ValueError):run_sequence(['pci','pci'])
    with pytest.raises(ValueError):run_sequence(['arbitrary'])


def test_collection_failure_is_explicit_for_every_profile():
    def broken():raise PermissionError('private details')
    result=run_sequence(collect=broken)
    assert len(result['profiles'])==6
    assert all(any(a['code']=='COLLECTION_ERROR' for a in p['alerts']) for p in result['profiles'])
    assert all(r['assessment']=='not_evaluated' for p in result['profiles'] for r in p['requirements'])


def test_stig_unverified_target_is_blocked_without_reusing_another_os_benchmark():
    result=evaluate('stig',snapshot())
    assert result['status']=='blocked' and len(result['requirements'])==1
    assert result['requirements'][0]['assessment']=='not_evaluated'
    assert 'STIG_BENCHMARK_UNVERIFIED' in {a['code'] for a in result['alerts']}
    assert 'upstream_rules' not in result['requirements'][0]


def test_nist_high_exact_official_selection_and_observations_do_not_complete_controls():
    data=inventory('nist-high');ids={r['id'] for r in data['requirements']}
    assert len(ids)==370 and {'ac-2','cm-6','ia-2','si-2'}<=ids
    assert data['metadata_version']=='5.2.0'
    assert data['source']['sha256']=='a408708dcc11c864ebf98e8df9f64c07e0daf778e33f8bd71b40120da3db6a96'
    result=evaluate('nist-high',snapshot());si2=next(r for r in result['requirements'] if r['id']=='si-2')
    assert si2['assessment']=='attention_observed'
    assert all(r['assessment'] not in ('pass','compliant') for r in result['requirements'])
    assert result['compliance_score'] is None and result['certified'] is False


def test_pci_top_level_review_never_assumes_card_scope_or_mfa():
    result=evaluate('pci',snapshot())
    assert len(result['requirements'])==12
    assert [r['id'] for r in result['requirements']]==list(map(str,range(1,13)))
    assert next(r for r in result['requirements'] if r['id']=='3')['assessment']=='not_evaluated'
    assert next(r for r in result['requirements'] if r['id']=='8')['assessment']=='not_evaluated'
    assert any(a['code']=='PCI_SCOPE_REQUIRED' for a in result['alerts'])


def test_private_reports_preserve_alerts_escape_html_and_cannot_overwrite(tmp_path):
    from companies.audit.sectors.compliance.report import export,render
    result=run_sequence(['pci'],collect=snapshot)
    result['profiles'][0]['requirements'][0]['title']='<script>secret</script>'
    assert '<script>secret' not in render(result)
    out=tmp_path/'report';export(result,out)
    assert json.loads((out/'alertas.json').read_text())==result['alerts']
    assert all(p.stat().st_mode&0o077==0 for p in out.iterdir())
    tasks=json.loads((out/'tarefas.json').read_text())['tasks']
    assert len(tasks)==12 and all(t['status']=='pending_review' for t in tasks)
    with pytest.raises(FileExistsError):export(result,out)


@pytest.mark.parametrize('profile,count',[('iso27001',7),('iso27002',4)])
def test_iso_is_management_review_not_a_complete_control_implementation(profile,count):
    result=evaluate(profile,snapshot())
    assert len(result['requirements'])==count and result['status']=='partial'
    assert 'not the complete licensed requirements' in result['source']['scope']
    assert any(a['code']=='ISO_LICENSE_AND_EVIDENCE_REQUIRED' for a in result['alerts'])
    assert result['compliance_score'] is None


def test_unknown_or_other_os_observations_never_count_as_partial_evidence():
    data=dict(supported=True,findings=[dict(id='SG-03-KPTR',status='unknown')])
    result=evaluate('cis-l2',data)
    assert all(r['assessment']=='not_evaluated' for r in result['requirements'])
    data=snapshot();data['supported']=False
    result=evaluate('nist-high',data)
    assert all(r['assessment']=='not_evaluated' for r in result['requirements'])
    assert any(a['code']=='HOST_SCOPE_UNVERIFIED' for a in result['alerts'])
