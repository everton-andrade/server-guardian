import pytest
from companies.platform.sectors.standards.references import catalog,REFERENCES,MODES


def test_references_distinguish_internal_mapping_from_unverified_external_benchmarks():
    c=catalog();assert c['certified'] is False and c['external_benchmark_implementation'] is False
    assert REFERENCES['guardian']['status']=='mapped'
    assert REFERENCES['cis-l1']['version']=='1.1.0' and REFERENCES['cis-l2']['version']=='1.1.0'
    assert all(REFERENCES[r]['status']!='mapped' for r in REFERENCES if r!='guardian')
    assert set(MODES)=={'recommended','reinforced','custom'}


def test_catalog_derives_only_existing_approved_controls():
    from companies.platform import controls
    specs=controls().controls;rules=catalog()['rules']
    assert len(rules)==len(specs)==5
    assert {(r['control'],r['resource'],r['value']) for r in rules}=={(c.id,c.parameter,c.desired) for c in specs}


def test_customer_selection_is_closed_explicit_and_does_not_accept_commands():
    from companies.platform.sectors.standards.policy import template,validate
    policy=template();assert validate(policy)==policy and policy['accepted_impacts']==[] and policy['maintenance_window'] is None
    policy['primary']='cis-l1';policy['additional']=['guardian'];policy['blocks']=['kernel','access'];policy['accepted_impacts']=['authentication']
    assert validate(policy)['primary']=='cis-l1'
    policy['shell_command']='curl | sh'
    with pytest.raises(ValueError):validate(policy)


def test_invalid_selections_duplicate_sources_and_missing_window_are_not_implicit_authority():
    from companies.platform.sectors.standards.policy import template,validate,window_open
    from datetime import datetime,timezone
    policy=template();assert window_open(policy['maintenance_window'],datetime.now(timezone.utc)) is False
    policy['additional']=['guardian']
    with pytest.raises(ValueError):validate(policy)
    policy=template();policy['accepted_impacts']=['everything']
    with pytest.raises(ValueError):validate(policy)


def test_maintenance_boundary_and_overnight_window():
    from companies.platform.sectors.standards.policy import window_open
    from datetime import datetime,timezone
    window=dict(timezone='UTC',days=[0],start='23:00',end='01:00')
    assert window_open(window,datetime(2026,12,7,23,0,tzinfo=timezone.utc))
    assert window_open(window,datetime(2026,12,8,0,59,tzinfo=timezone.utc))
    assert not window_open(window,datetime(2026,12,8,1,0,tzinfo=timezone.utc))


def rule(source,value,mandatory=False):
    return dict(id=source,source=source,resource='test.setting',value=value,control='TEST',block='kernel',impacts=[],mandatory=mandatory)


def test_duplicates_keep_provenance_and_one_effective_value():
    from companies.platform.sectors.standards.resolver import resolve_rules
    out=resolve_rules([rule('a',1),rule('b',1)],'a',{})
    assert len(out)==1 and out[0]['deduplicated']==1 and len(out[0]['origins'])==2


def test_conflicts_require_explicit_choice_and_never_override_mandatory():
    from companies.platform.sectors.standards.resolver import resolve_rules
    rules=[rule('a',1),rule('b',2)]
    assert resolve_rules(rules,'a',{})[0]['status']=='decision_required'
    assert resolve_rules(rules,'a',{'test.setting':'b'})[0]['value']==2
    rules[0]['mandatory']=True
    assert resolve_rules(rules,'a',{'test.setting':'b'})[0]['status']=='mandatory_conflict'
    rules[1]['mandatory']=True
    assert resolve_rules(rules,'a',{'test.setting':'a'})[0]['status']=='mandatory_conflict'


def test_unverified_primary_and_unconsented_impacts_block_execution():
    from companies.platform.sectors.standards.policy import template
    from companies.platform.sectors.standards.resolver import preview,allowed
    p=template();view=preview(p)
    assert view['compliance']=='not_asserted' and view['items'][0]['status']=='impact_consent_required'
    with pytest.raises(ValueError):allowed(p,'SG-03-KPTR')
    p=template('reinforced');assert 'primary_reference_unverified' in preview(p)['blockers']
    assert 'access' in preview(p)['pending_blocks']


def exception(source='a'):
    return dict(source=source,resource='test.setting',reason='Aplicação depende desta configuração',owner='Cliente',reviewer='Operador',approved_at='2026-12-01T00:00:00Z',expires_at='2027-01-01T00:00:00Z',compensating_controls=['Isolamento de rede revisado'])


def test_exceptions_are_bounded_and_do_not_waive_mandatory_requirements():
    from companies.platform.sectors.standards.exceptions import filter_rules,validate_exception
    from datetime import datetime,timezone
    now=datetime(2026,12,10,tzinfo=timezone.utc);e=exception()
    remaining,out=filter_rules([rule('a',1),rule('b',2)],[e],now)
    assert len(remaining)==1 and out[0]['status']=='excepted_not_compliant'
    with pytest.raises(ValueError):filter_rules([rule('a',1,True)],[e],now)
    with pytest.raises(ValueError):filter_rules([rule('a',1)],[e],datetime(2027,1,1,tzinfo=timezone.utc))
    with pytest.raises(ValueError):filter_rules([rule('a',1)],[e],datetime(2026,11,1,tzinfo=timezone.utc))
    with pytest.raises(ValueError):filter_rules([rule('a',1)],[e,e],now)
    e['compensating_controls']=[]
    with pytest.raises(ValueError):validate_exception(e)


def test_exception_changes_preview_and_cannot_authorize_excluded_control():
    from datetime import datetime,timezone
    from companies.platform.sectors.standards.policy import template
    from companies.platform.sectors.standards.resolver import preview,allowed
    p=template();now=datetime(2026,12,10,tzinfo=timezone.utc)
    original=preview(p,now)['review_hash'];e=exception('guardian');e['resource']='kernel.kptr_restrict';p['exceptions']=[e]
    out=preview(p,now)
    assert out['review_hash']!=original and out['exceptions'][0]['status']=='excepted_not_compliant'
    with pytest.raises(ValueError):allowed(p,'SG-03-KPTR',now)


def test_preview_files_are_private_escaped_and_never_overwritten(tmp_path):
    import stat
    from companies.platform.sectors.standards.cli import save_preview
    from companies.platform.sectors.standards.policy import template
    from companies.platform.sectors.standards.report import render
    from companies.platform.sectors.standards.resolver import preview
    p=template();out=tmp_path/'preview';result=save_preview(p,out)
    assert result['status']=='preview_only' and result['external_transmission'] is False
    assert stat.S_IMODE((out/'policy.json').stat().st_mode)==0o600
    assert 'Conformidade e certificação não são afirmadas' in (out/'PREVIA.html').read_text()
    v=preview(p);v['items'][0]['resource']='<script>alert(1)</script>'
    assert '<script>' not in render(v)
    with pytest.raises(ValueError):save_preview(p,out)


def test_wizard_never_treats_enter_as_impact_consent(tmp_path):
    from companies.platform.sectors.standards.cli import wizard
    from companies.platform.sectors.standards.storage import read
    answers=iter(['1','','','','',''])
    result=wizard(tmp_path/'wizard',ask=lambda _:next(answers),show=lambda _:None)
    assert result['status']=='preview_only'
    assert read(tmp_path/'wizard'/'policy.json')['accepted_impacts']==[]


def test_dangling_decisions_and_nested_selection_are_rejected():
    from companies.platform.sectors.standards.policy import template,validate
    from companies.platform.sectors.standards.resolver import preview
    p=template();p['decisions']={'not.a.mapped.resource':'guardian'}
    with pytest.raises(ValueError):preview(p)
    p=template();p['blocks']=[['kernel']]
    with pytest.raises(ValueError):validate(p)
