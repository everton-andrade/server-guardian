import json
from unittest.mock import patch

import pytest
from block_catalog import BlockCatalog
from execution_campaign import Campaign, outcome, units


def batch(*states, health=None):
    return dict(steps=[dict(status=s, detail=dict(after_rollback=health or [])) for s in states])


def test_modes_share_order_and_never_duplicate_controls():
    selection = BlockCatalog().select(['kernel-completo', 'kernel-diagnostico'])
    for mode, count in [('passo-a-passo', 5), ('blocos', 3), ('completo', 1)]:
        result = units(selection, mode)
        ids = [cid for unit in result for cid in unit['controls']]
        assert len(result) == count
        assert ids == [c.id for c in selection.controls]
        assert len(set(ids)) == 5


@pytest.mark.parametrize('states,expected', [
    (['verified_after_reboot'], 'verificado'),
    (['pending_reboot', 'queued'], 'pendente_reboot'),
    (['verified_after_reboot', 'queued'], 'pendente_grupo'),
    (['manual_intervention'], 'interrompido'),
    (['pending_reconciliation'], 'interrompido'),
    (['precheck_failed', 'queued'], 'ignorado'),
    (['service_failed_no_change'], 'interrompido'),
    ([], 'interrompido'),
])
def test_uncertainty_is_never_treated_as_a_skippable_failure(states, expected):
    assert outcome(batch(*states)) == expected


def test_restore_requires_application_health_not_just_a_rollback_receipt():
    assert outcome(batch('restored')) == 'interrompido'
    assert outcome(batch('restored', health=[{'passed': False}])) == 'interrompido'
    assert outcome(batch('restored', health=[{'passed': True}])) == 'revertido'


def ready(tmp_path):
    c = Campaign(tmp_path)
    op = tmp_path / 'operation'
    op.mkdir()
    (op / 'group.json').write_text('{}')
    from control_catalog import digest
    entries = []
    for i in range(2):
        plan = dict(id=str(i), plan_hash=str(i))
        path = tmp_path / ('plan-' + str(i) + '.json')
        path.write_text(json.dumps(plan))
        entries.append(dict(id=str(i), hash=str(i), path=path.name, control='c' + str(i)))
    active = dict(unit='all', plans=entries, configuration_hash=digest({}))
    active['approval'] = digest(active)
    data = dict(mode='completo', units=[{'name': 'all', 'controls': ['c0', 'c1']}],
                index=0, history=[], active=active, status='aguardando_aprovacao', selection={'blocks': []})
    c.write(data)
    return c, active['approval']


def test_wrong_approval_and_changed_plan_never_execute(tmp_path):
    c, approval = ready(tmp_path)
    with patch('execution_campaign.run_plan') as run:
        with pytest.raises(ValueError):
            c.execute('wrong')
        (tmp_path / 'plan-0.json').write_text('{"id":"changed","plan_hash":"0"}')
        with pytest.raises(ValueError):
            c.execute(approval)
        run.assert_not_called()


def test_complete_attempts_independent_controls_and_waits_for_boot(tmp_path):
    c, approval = ready(tmp_path)
    with patch('execution_campaign.run_plan', return_value=batch('pending_reboot')) as run:
        result = c.execute(approval)
        assert run.call_count == 2
    assert result['status'] == 'pendente_reboot'
    assert result['index'] == 0


def test_unknown_failure_stops_and_durable_intent_prevents_blind_retry(tmp_path):
    c, approval = ready(tmp_path)
    with patch('execution_campaign.run_plan', side_effect=TimeoutError) as run:
        assert c.execute(approval)['status'] == 'interrompido'
        assert run.call_count == 1
        with pytest.raises(ValueError):
            c.execute(approval)


def test_safe_precheck_failure_skips_and_reports_partial(tmp_path):
    c, approval = ready(tmp_path)
    with patch('execution_campaign.run_plan', side_effect=[batch('precheck_failed'), batch('verified_after_reboot')]):
        result = c.execute(approval)
    assert result['status'] == 'concluido_parcialmente'
    assert result['history'][0]['plans'][0]['status'] == 'ignorado'


def test_verified_recovery_can_continue_but_unhealthy_recovery_stops(tmp_path):
    c, approval = ready(tmp_path)
    with patch('execution_campaign.run_plan', side_effect=[batch('restored', health=[{'passed': True}]), batch('verified_after_reboot')]) as run:
        assert c.execute(approval)['status'] == 'concluido_parcialmente'
        assert run.call_count == 2


def test_reboot_reconciliation_requires_new_approval_for_queued_peers(tmp_path):
    import sqlite3
    c, approval = ready(tmp_path)
    with patch('execution_campaign.run_plan', return_value=batch('pending_reboot')):
        c.execute(approval)
    with patch('execution_campaign.store', side_effect=lambda _: sqlite3.connect(':memory:')), patch(
        'execution_campaign.summary', return_value=batch('pending_reboot')
    ), patch('execution_campaign.reconcile', side_effect=[
        batch('verified_after_reboot', 'queued'), batch('verified_after_reboot')
    ]):
        result = c.verify()
    assert result['status'] == 'aguardando_aprovacao'
    fresh = result['active']['approval']
    assert fresh != approval
    with patch('execution_campaign.run_plan', return_value=batch('verified_after_reboot')) as run:
        with pytest.raises(ValueError):
            c.execute(approval)
        assert c.execute(fresh)['status'] == 'concluido'
        assert run.call_count == 1


def test_failed_prerequisite_blocks_dependent_control_even_in_complete_mode(tmp_path):
    from types import SimpleNamespace
    c, approval = ready(tmp_path)
    data = c.read()
    data['selection'] = dict(blocks=['first', 'dependent'], controls=[
        dict(id='c0', selected_by=['first']), dict(id='c1', selected_by=['dependent'])])
    c.write(data)
    catalog = SimpleNamespace(order=['first', 'dependent'], blocks={
        'first': dict(controls=['c0'], requires=[]),
        'dependent': dict(controls=['c1'], requires=['first']),
    })
    with patch('execution_campaign.BlockCatalog', return_value=catalog), patch(
        'execution_campaign.run_plan', return_value=batch('precheck_failed')
    ) as run:
        result = c.execute(approval)
    assert run.call_count == 1
    assert result['status'] == 'concluido_parcialmente'
    assert result['history'][0]['plans'][1]['reason'] == 'dependency_not_verified'


def test_completed_campaign_is_rechecked_after_external_recovery(tmp_path):
    c, approval = ready(tmp_path)
    with patch('execution_campaign.run_plan', return_value=batch('verified_after_reboot')):
        c.execute(approval)
    def restored(entry, refresh=False):
        assert refresh is True
        entry['status'] = 'revertido'
    with patch.object(c, 'check_entry', side_effect=restored) as check:
        assert c.verify()['status'] == 'recuperado'
        assert check.call_count == 2


def test_failed_restoration_health_overrides_an_old_successful_check():
    document=batch('restored', health=[{'passed': True}])
    document['steps'][0]['detail']['restoration_health']=[{'passed': False}]
    assert outcome(document)=='interrompido'
