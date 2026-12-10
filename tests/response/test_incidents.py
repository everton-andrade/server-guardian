"""Exercise real Platform authentication and case storage with synthetic Agent transport."""
import json
from types import SimpleNamespace
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from companies.platform.api import accounts
from companies.response.api import incidents
from sg00 import controller
from sg00.identity import identity_create
from tools.saas.machines import Machines

PASSWORD = 'synthetic-response-test-password'


@pytest.fixture
def setup(tmp_path, monkeypatch):
    platform = accounts(tmp_path / 'platform')
    platform.bootstrap('owner', PASSWORD)
    owner = platform.auth.login('owner', PASSWORD)
    customer = platform.create_organization(owner, 'Customer')['id']
    other = platform.create_organization(owner, 'Other customer')['id']
    outsider = platform.create_user(owner, customer, 'customer', 'admin', PASSWORD)
    team = platform.create_user(owner, customer, 'responder', 'operator', PASSWORD)
    foreign = platform.create_user(owner, other, 'other', 'admin', PASSWORD)
    agent = tmp_path / 'agent'
    controller_state = tmp_path / 'controller'
    identity_create(agent, 'agent')
    identity_create(controller_state, 'controller')
    ssh = tmp_path / 'ssh'
    ssh.write_text('synthetic SSH configuration')
    hosts = tmp_path / 'hosts'
    hosts.write_text('synthetic host pin')
    calls = []

    def exchange(_ssh, _hosts, _state, identity, *, fleet_inventory):
        assert fleet_inventory is True
        calls.append(identity['id'])
        return dict(status='success', server_id=identity['id'], request_id=str(uuid4()),
                    result={'inventory': {'kernel': 'synthetic'}})

    monkeypatch.setattr(controller, 'exchange', exchange)
    machines = Machines(platform)
    connection = dict(ssh_config=ssh, known_hosts=hosts, controller_state=controller_state,
                      agent_public=agent / 'identity.json')
    invite = machines.invite(owner, customer, 'workstation', connection)
    machine = machines.enroll(owner, invite['invite'])['id']
    calls.clear()
    state = tmp_path / 'response'
    response = incidents(state, tmp_path / 'platform')
    policy = state / 'team.json'
    policy.write_text(json.dumps([team['id'], foreign['id']]))
    policy.chmod(0o600)
    token = platform.auth.login('responder', PASSWORD, customer)
    outsider_token = platform.auth.login('customer', PASSWORD, customer)
    foreign_token = platform.auth.login('other', PASSWORD, other)
    expiry = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    case = response.open(token, customer, machine, 'CLIENT-42', 'Suspeita de acesso indevido', expiry)
    return response, token, case, calls, outsider_token, foreign_token, policy, ssh, machines


def test_incident_collects_and_links_existing_observation(setup):
    response, token, case, calls, _, _, _, _, machines = setup
    result = response.collect(token, case['id'])
    assert result['status'] == 'current'
    assert calls == [case['agent']]
    assert machines.history(token, case['organization'], case['machine'])[0]['id'] == result['observation_id']
    response.note(token, case['id'], 'containment', 'Isolamento local registrado no chamado')
    response.note(token, case['id'], 'recovery', 'Aplicação verificada pelo cliente')
    response.note(token, case['id'], 'close', 'Atendimento concluído')
    saved = response.show(token, case['id'])
    assert saved['closed']
    assert [event['action'] for event in saved['events']] == [
        'opened', 'collection_started', 'collection_finished', 'containment', 'recovery', 'close']
    with pytest.raises(PermissionError):
        response.collect(token, case['id'])
    assert calls == [case['agent']]


def test_customer_foreign_team_member_and_revoked_member_cannot_collect(setup):
    response, token, case, calls, outsider, foreign, policy, _, _ = setup
    for unauthorized in (outsider, foreign, 'invalid token'):
        with pytest.raises(PermissionError):
            response.collect(unauthorized, case['id'])
        with pytest.raises(PermissionError):
            response.show(unauthorized, case['id'])
    policy.write_text('[]')
    with pytest.raises(PermissionError):
        response.collect(token, case['id'])
    assert not calls


def test_expired_authorization_and_changed_transport_pin_fail_closed(setup, monkeypatch):
    response, token, case, calls, _, _, _, ssh, _ = setup
    from companies.response.sectors.incidents import service
    with monkeypatch.context() as patch:
        patch.setattr(service, 'time', SimpleNamespace(time=lambda: case['expires']))
        with pytest.raises(PermissionError):
            response.collect(token, case['id'])
    ssh.write_text('changed')
    result = response.collect(token, case['id'])
    assert result['status'] == 'unavailable'
    assert 'observation_id' not in result
    assert not calls


def test_cli_reads_private_session_and_renders_case(setup, capsys):
    from companies.response.sectors.incidents.cli import main

    response, token, case, _, _, _, _, _, _ = setup
    state = response.store.directory
    path = state / 'session.token'
    path.write_text(token)
    path.chmod(0o600)
    args = ['--state', str(state), '--platform-state', str(state.parent / 'platform'),
            '--session-file', str(path), 'show', case['id']]
    assert main(args) == 0
    output = capsys.readouterr().out
    assert token not in output
    assert json.loads(output)['id'] == case['id']


def test_alerts_follow_new_observations_without_dispatch_and_keep_failure_history(setup, monkeypatch):
    response, token, case, calls, _, _, _, ssh, _ = setup
    identifier = case['id']
    baseline = response.alerts(token, identifier)
    assert baseline['health'] == 'verified'
    assert baseline['observation_id']
    assert not calls
    assert response.alerts(token, identifier) == baseline

    def issue(_ssh, _hosts, _state, identity, *, fleet_inventory):
        calls.append(identity['id'])
        return dict(status='success', server_id=identity['id'], request_id=str(uuid4()),
                    result={'inventory': {'kernel': 'changed', 'maintenance': {'updates': 1}}})

    original_exchange = controller.exchange
    monkeypatch.setattr(controller, 'exchange', issue)
    observation = response.collect(token, identifier)
    changed = response.alerts(token, identifier)
    assert changed['observation_id'] == observation['observation_id']
    assert {'baseline_changed:kernel', 'updates_pending'} <= set(changed['active'])
    assert changed['alert_event_id'] != baseline['alert_event_id']

    original = ssh.read_text()
    ssh.write_text('changed pin')
    assert response.collect(token, identifier)['status'] == 'unavailable'
    unavailable = response.alerts(token, identifier)
    assert unavailable['health'] == 'unavailable'
    assert set(unavailable['active']) == set(changed['active']) | {'collection:unavailable'}
    assert len(calls) == 1

    ssh.write_text(original)
    monkeypatch.setattr(controller, 'exchange', original_exchange)
    response.collect(token, identifier)
    restored = response.alerts(token, identifier)
    assert restored['health'] == 'verified'
    assert restored['active'] == baseline['active']
    assert response.alerts(token, identifier) == restored
    events = [event for event in response.show(token, identifier)['events'] if event['action'] == 'alerts_changed']
    assert len(events) == 4
    assert {'collection:unavailable', 'updates_pending'} <= set(events[-1]['detail']['cleared'])


def test_alerts_detect_stale_and_recheck_operator_and_case(setup, monkeypatch):
    response, token, case, calls, outsider, foreign, policy, _, machines = setup
    identifier = case['id']
    machines.schedule(outsider, case['organization'], 60)
    initial = response.alerts(token, identifier)
    assert initial['stale_after_seconds'] == 120
    now = response.fleet.service.auth.clock()
    monkeypatch.setattr(response.fleet.service.auth, 'clock', lambda: now + 121)
    stale = response.alerts(token, identifier)
    assert stale['health'] == 'stale'
    assert 'collection:stale' in stale['active']
    assert not calls
    for invalid in (outsider, foreign):
        with pytest.raises(PermissionError):
            response.alerts(invalid, identifier)
    original = policy.read_text()
    policy.write_text('[]')
    with pytest.raises(PermissionError):
        response.alerts(token, identifier)
    policy.write_text(original)
    with monkeypatch.context() as patch:
        from companies.response.sectors.incidents import service
        patch.setattr(service, 'time', SimpleNamespace(time=lambda: case['expires']))
        with pytest.raises(PermissionError):
            response.alerts(token, identifier)
    response.note(token, identifier, 'close', 'Fim do monitoramento')
    with pytest.raises(PermissionError):
        response.alerts(token, identifier)


def test_watch_prints_initial_state_and_changes_then_ends_on_revocation(capsys, monkeypatch):
    from companies.response.sectors.incidents import cli

    results = iter([{'active': []}, {'active': []}, {'active': ['collection:stale']}, PermissionError()])

    def alerts(token, identifier):
        assert (token, identifier) == ('session', 'case')
        result = next(results)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(cli, 'time', SimpleNamespace(sleep=lambda interval: None))
    assert cli.watch(SimpleNamespace(alerts=alerts), 'session', ['case'], 5) == 1
    assert [json.loads(line) for line in capsys.readouterr().out.splitlines()] == [
        {'active': []}, {'active': ['collection:stale']}, {'case_id': 'case', 'status': 'access_ended'},
    ]


def test_scheduled_platform_worker_updates_watched_case(setup):
    from tools.saas.monitor import tick

    response, token, case, calls, manager, _, _, _, machines = setup
    identifier = case['id']
    baseline = response.alerts(token, identifier)
    machines.schedule(manager, case['organization'], 60)
    assert tick(machines)['items'] == [{'id': case['machine'], 'status': 'collected'}]
    latest = response.alerts(token, identifier)
    assert latest['observation_id'] > baseline['observation_id']
    assert latest['active'] == baseline['active']
    assert latest['alert_event_id'] == baseline['alert_event_id']
    assert calls == [case['agent']]


def test_private_dashboard_http(setup):
    import http.client
    import threading
    from http.server import ThreadingHTTPServer
    from urllib.parse import urlencode
    from companies.response.sectors.incidents.web import handler

    response, token, case, calls, outsider, _, policy, _, _ = setup
    server = ThreadingHTTPServer(('127.0.0.1', 0), None)
    origin = 'http://127.0.0.1:' + str(server.server_port)
    server.RequestHandlerClass = handler(response, origin)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    def request(method, path, session='', **fields):
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port)
        headers = {'Cookie': 'guardian_response=' + session}
        if fields:
            headers.update(Origin=origin)
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        conn.request(method, path, urlencode(fields), headers)
        result = conn.getresponse()
        data = result.read().decode()
        conn.close()
        return result, data

    try:
        url = '/machines/' + case['id']
        assert request('GET', '/')[0].status == 401
        assert request('GET', '/', outsider)[0].status == 403
        login, _ = request('POST', '/login', name='responder', password=PASSWORD, organization=case['organization'])
        assert login.status == 303 and 'HttpOnly' in login.getheader('Set-Cookie')
        assert url in request('GET', '/', token)[1]
        assert 'Customer' in request('GET', '/directory', token)[1]
        assert 'Other customer' not in request('GET', '/directory', token)[1]
        opened, _ = request('POST', '/cases', token, organization=case['organization'], machine=case['machine'],
                            ticket='WEB', summary='Teste do navegador', expires='2099-01-01T12:00')
        assert opened.status == 303
        assert 'Acesso e privilégios' in request('GET', url, token)[1]
        assert request('POST', url+'/collect', token)[0].status == 403
        assert not calls
        assert request('POST', url+'/collect', token, submit='1')[0].status == 303
        assert len(calls) == 1
        policy.write_text('[]')
        assert request('GET', url, token)[0].status == 403
    finally:
        server.shutdown()
        thread.join()
        server.server_close()
