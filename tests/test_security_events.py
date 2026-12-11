"""Event delivery, coverage, bounded retention and existing dashboard authorization."""
import http.client
import json
import os
import re
import time
from threading import Thread
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from sg00.event_sensor import CAPACITY, Sensor, snapshot
from security_events import EventStore, render


@pytest.fixture
def sensor(tmp_path, monkeypatch):
    monkeypatch.setattr(Sensor, 'files', lambda self: {'test': 'available'})
    monkeypatch.setattr(Sensor, 'administrators', lambda self: 'available')
    monkeypatch.setattr(Sensor, 'listeners', lambda self: 'available')
    obj = Sensor(tmp_path / 'sensor')
    yield obj
    obj.close()


def entry(number, **extra):
    return {'__CURSOR': str(number), '__REALTIME_TIMESTAMP': str(int(time.time()) * 1000000),
            '_SYSTEMD_UNIT': 'ssh.service', '_UID': '0',
            'MESSAGE': 'Failed password for secret-user from 192.0.2.5 port 2345 ssh2', **extra}


def test_reopen_cursor_redaction_metadata_and_malformed(sensor):
    sensor.tick([entry(1), entry(2, _SYSTEMD_UNIT='user@1000.service'),
                 entry(3, __REALTIME_TIMESTAMP='bad'), [], entry(4, MESSAGE=['bad'])])
    path = sensor.root
    result = snapshot(path)
    assert [r['kind'] for r in result['events']] == ['sensor_started', 'auth_failure']
    assert 'secret-user' not in json.dumps(result)
    assert sensor.get('cursor') == '4'
    other = Sensor(path)
    try:
        assert other.get('cursor') == '4'
        assert other.snapshot()['epoch'] == result['epoch']
    finally:
        other.close()


def test_ring_gap_resume_dedup_and_epoch(sensor, tmp_path):
    store = EventStore(tmp_path / 'controller' / 'events.sqlite')
    first = sensor.tick([])
    store.ingest('pinned-server', 'Debian', first)
    for i in range(70):
        with sensor.db:
            sensor.emit('file_changed', '/etc/example', 'Changed')
    sensor.tick([])
    resumed = sensor.snapshot()
    assert len(resumed['events']) == CAPACITY
    store.ingest('pinned-server', 'Debian', resumed)
    before = store.document()
    assert len([a for a in before['alerts'] if a['rule'] == 'gap']) == 1
    store.ingest('pinned-server', 'Debian', resumed)
    assert store.document()['alerts'] == before['alerts']
    assert store.document()['events'] == before['events']
    resumed['epoch'] = str(uuid4())
    store.ingest('pinned-server', 'Debian', resumed)
    assert len([a for a in store.document()['alerts'] if a['rule'] == 'gap']) == 3


def test_auth_window_ack_staleness_and_no_false_clean(sensor, tmp_path):
    now = int(time.time())
    clock = [now]
    store = EventStore(tmp_path / 'events.sqlite', lambda: clock[0])
    sensor.tick([entry(i) for i in range(5)])
    store.ingest('vm', 'VM Debian', sensor.snapshot())
    doc = store.document()
    assert len(doc['alerts']) == 1 and doc['alerts'][0]['rule'] == 'ssh_burst'
    assert doc['machines'][0]['fresh']
    assert store.acknowledge(doc['alerts'][0]['id'], 'operator')
    assert not store.acknowledge(doc['alerts'][0]['id'], 'operator')
    store.failure('vm', 'VM Debian')
    assert not store.document()['machines'][0]['fresh']
    store.ingest('vm', 'VM Debian', sensor.snapshot())
    clock[0] += 181
    assert not store.document()['machines'][0]['fresh']
    assert 'desatualizada' in render(store.document(), '', False, '')


@pytest.mark.parametrize('mutation', [lambda b: b['events'].append(dict(b['events'][0])),
    lambda b: b.update(next_seq=-1), lambda b: b.update(collected_at=2**60),
    lambda b: b['events'][0].update(subject='a\nb'), lambda b: b.update(epoch='bad')])
def test_invalid_batches_no_partial_insert(sensor, tmp_path, mutation):
    batch = sensor.tick([])
    mutation(batch)
    store = EventStore(tmp_path / 'events.sqlite')
    with pytest.raises(ValueError):
        store.ingest('vm', 'vm', batch)
    assert not store.document()['events']
    assert store.document()['machines'][0]['status'] == 'invalid_batch'


def test_retention_expiry(sensor, tmp_path):
    clock = [int(time.time())]
    store = EventStore(tmp_path / 'events.sqlite', lambda: clock[0])
    batch = sensor.tick([])
    store.ingest('vm', 'vm', batch)
    clock[0] += 8 * 86400
    assert store.document()['events'] == []


def test_private_files_and_read_only_missing(tmp_path):
    assert snapshot(tmp_path / 'missing') == {'schema': 1, 'status': 'unavailable'}
    assert not (tmp_path / 'missing/events.sqlite').exists()
    path = tmp_path / 'bad.sqlite'
    path.write_text('')
    path.chmod(0o644)
    with pytest.raises(ValueError):
        EventStore(path)
    root = tmp_path / 'exposed'
    root.mkdir(mode=0o755)
    root.chmod(0o755)
    with pytest.raises(ValueError):
        Sensor(root)


def test_dashboard_reader_operator_csrf_origin_and_escaping(sensor, tmp_path):
    from controller_auth import Auth
    from fleet_dashboard import make_server
    auth = Auth(tmp_path / 'private' / 'auth.sqlite')
    store = EventStore(tmp_path / 'security-events.sqlite')
    sensor.tick([])
    with sensor.db:
        sensor.emit('file_changed', '<script>alert(1)</script>', 'Changed')
    store.ingest('vm', 'Debian', sensor.snapshot())
    alert_id = store.document()['alerts'][0]['id']
    for role in ['reader', 'operator']:
        auth.add_user(role, role, 'long-test-password')
    server = make_server([], tmp_path / 'journal', 0, auth)
    thread = Thread(target=server.serve_forever)
    thread.start()
    def request(method, path, fields=None, cookie=None, origin=None):
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
        headers = {'Content-Type': 'application/x-www-form-urlencoded'}
        if cookie:
            headers['Cookie'] = cookie
        if origin:
            headers['Origin'] = origin
        conn.request(method, path, urlencode(fields) if fields is not None else None, headers)
        response = conn.getresponse()
        result = response.status, dict(response.getheaders()), response.read().decode()
        conn.close()
        return result
    try:
        assert request('GET', '/security')[0] == 303
        for role in ['reader', 'operator']:
            cookie = request('POST', '/login', dict(username=role, password='long-test-password'))[1]['Set-Cookie']
            page = request('GET', '/security', cookie=cookie)
            assert page[0] == 200 and '<script>' not in page[2] and '&lt;script&gt;' in page[2]
            assert ('Confirmar leitura' in page[2]) == (role == 'operator')
            exported = json.loads(request('GET', '/security/export', cookie=cookie)[2])
            assert exported['schema'] == 1
            session = cookie.split(';', 1)[0].split('=', 1)[1]
            csrf = auth.session(session)['csrf']
            form = dict(token=csrf, id=alert_id)
            assert request('POST', '/security/ack', dict(token='bad', id=alert_id), cookie)[0] == 403
            assert request('POST', '/security/ack', form, cookie, 'null')[0] == 403
            assert request('POST', '/security/ack', form, cookie)[0] == (303 if role == 'operator' else 403)
        assert store.document()['alerts'][0]['actor'] == 'operator'
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_sensor_cli_disable_preserves_database(tmp_path, monkeypatch):
    from event_monitor import main, units
    monkeypatch.setattr(Sensor, 'files', lambda self: {})
    monkeypatch.setattr(Sensor, 'administrators', lambda self: 'unavailable')
    monkeypatch.setattr(Sensor, 'listeners', lambda self: 'unavailable')
    import sg00.event_sensor
    monkeypatch.setattr(sg00.event_sensor, 'read_journal', lambda cursor: ([], 'unavailable'))
    state = tmp_path / 'state'
    assert main(['sensor-enable', '--state', str(state)]) == 0
    assert main(['sensor-once', '--state', str(state)]) == 0
    assert main(['sensor-disable', '--state', str(state)]) == 0
    assert main(['sensor-once', '--state', str(state)]) == 2
    assert (state / 'security-events/events.sqlite').is_file()
    service, timer = units('sensor', state, [], None)
    assert 'NoNewPrivileges=yes' in service and '60s' in timer


def test_signed_event_envelope_and_tamper(sensor, tmp_path, monkeypatch):
    from server_guardian_core.canonical import canonical_json
    from sg00.identity import identity_create
    from sg00.security import process, request_new, verify_response, RejectedRequest, MAX_RESPONSE_BYTES
    controller, agent = tmp_path / 'controller-key', tmp_path / 'agent-key'
    public = identity_create(controller, 'controller')
    agent_public = identity_create(agent, 'agent')
    (agent / 'controller.json').write_text(json.dumps(public))
    sensor.tick([entry(i) for i in range(70)])
    monkeypatch.setenv('SG_SECURITY_EVENTS_STATE', str(sensor.root))
    monkeypatch.setenv('SG_FLEET_INVENTORY', '1')
    request = request_new(controller, agent_public)
    raw = process(agent, canonical_json(request))
    assert len(raw) < MAX_RESPONSE_BYTES
    response = verify_response(raw, request, agent_public)
    assert len(response['result']['inventory']['security_events']['events']) == 64
    tampered = json.loads(raw)
    tampered['result']['inventory']['security_events']['events'][0]['subject'] = 'tampered'
    with pytest.raises(RejectedRequest):
        verify_response(json.dumps(tampered).encode(), request, agent_public)


def test_cursor_replayed_after_rotation_not_duplicate(sensor):
    entries = [entry(i) for i in range(5)]
    sensor.tick(entries)
    before = sensor.snapshot()['events']
    sensor.tick(entries, 'partial: cursor lost')
    assert sensor.snapshot()['events'] == before
    assert sensor.snapshot()['coverage']['journal'].startswith('partial')


def test_old_signed_snapshot_cannot_roll_back_watermark(sensor, tmp_path):
    store = EventStore(tmp_path / 'events.sqlite')
    older = sensor.tick([])
    with sensor.db:
        sensor.emit('file_changed', '/etc/example', 'changed')
    store.ingest('vm', 'VM', sensor.tick([]))
    seq = store.document()['machines'][0]['seq']
    store.ingest('vm', 'VM', older)
    assert store.document()['machines'][0]['seq'] == seq


def test_unit_install_failure_removes_partial_units(tmp_path, monkeypatch):
    import event_monitor
    import subprocess
    monkeypatch.setattr(event_monitor.Path, 'home', lambda: tmp_path)
    calls = []
    def fail(command, **kwargs):
        calls.append(command)
        if kwargs.get('check') and 'enable' in command:
            raise subprocess.CalledProcessError(1, command)
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr(event_monitor.subprocess, 'run', fail)
    assert event_monitor.main(['timer-install', '--role', 'sensor']) == 2
    assert not list((tmp_path / '.config/systemd/user').glob('*.service'))
    assert not list((tmp_path / '.config/systemd/user').glob('*.timer'))
    assert any('disable' in call for call in calls)


def test_units_preserve_current_symlink(tmp_path, monkeypatch):
    import event_monitor
    monkeypatch.setattr(event_monitor, '__file__', str(tmp_path / 'current/src/tools/event_monitor.py'))
    service, _ = event_monitor.units('sensor', tmp_path / 'state', [], None)
    assert str(tmp_path / 'current/src/guardian-eventos.py') in service


def test_unavailable_journal_and_fake_sudo(sensor):
    sensor.tick([entry(1, _COMM='sudo', _UID='1000', MESSAGE='session opened for user root')], 'unavailable')
    assert not any(e['kind'] == 'privileged_session' for e in sensor.snapshot()['events'])
    assert sensor.snapshot()['coverage']['journal'] == 'unavailable'


def test_huge_inventory_keeps_signed_envelope_bounded(sensor, tmp_path, monkeypatch):
    from sg00 import fleet_inventory
    monkeypatch.setenv('SG_SECURITY_EVENTS_STATE', str(sensor.root))
    monkeypatch.setattr(fleet_inventory, 'records', lambda cmd: ['ii \tpackage-' + 'x' * 100 + str(i) for i in range(1000)] if cmd[0] == 'dpkg-query' else [])
    result = fleet_inventory.observe()
    assert 'items' not in result['packages']
    assert result['packages']['count'] == 1000


def test_store_refuses_shared_parent_and_hardlink(tmp_path):
    public = tmp_path / 'public'
    public.mkdir()
    public.chmod(0o777)
    with pytest.raises(ValueError):
        EventStore(public / 'events.sqlite')
    path = tmp_path / 'events.sqlite'
    EventStore(path)
    os.link(path, tmp_path / 'alias.sqlite')
    with pytest.raises(ValueError):
        EventStore(path)


def test_listener_event_limit_is_explicit(tmp_path, monkeypatch):
    import sg00.event_sensor as module
    obj = Sensor(tmp_path / 'sensor')
    try:
        with obj.db:
            obj.put('listeners', [])
            monkeypatch.setattr(module, 'bounded', lambda *a, **kw: ([f'LISTEN 0 1 127.0.0.1:{10000+i} 0.0.0.0:*'.encode() for i in range(20)], 'available'))
            assert obj.listeners().startswith('partial')
        assert len(obj.snapshot()['events']) == 16
    finally:
        obj.close()


def test_first_activation_after_disabled_audit_is_not_a_reset(sensor, tmp_path):
    store = EventStore(tmp_path / 'events.sqlite')
    store.failure('vm', 'VM', 'unavailable')
    store.ingest('vm', 'VM', sensor.tick([]))
    assert not store.document()['alerts']


def test_file_coverage_transition_with_unchanged_sequence(sensor, tmp_path):
    from copy import deepcopy
    store = EventStore(tmp_path / 'controller/events.sqlite')
    doc = sensor.tick([])
    subject = '/etc/ssh/sshd_config'
    doc['coverage']['files'] = {subject: 'available', '/etc/sudoers': 'unavailable'}
    doc['collected_at'] -= 10
    original = deepcopy(doc)
    store.ingest('srv', 'cli', doc)
    assert not store.document()['alerts']
    doc['collected_at'] += 1
    doc['coverage']['files'][subject] = 'unavailable'
    store.ingest('srv', 'cli', doc)
    store.ingest('srv', 'cli', original)
    assert store.document()['machines'][0]['coverage']['files'][subject] == 'unavailable'
    store.ingest('srv', 'cli', doc)
    alerts = store.document()['alerts']
    assert [(r['rule'], r['subject']) for r in alerts] == [('file_unavailable',subject)]
    doc['collected_at'] += 1
    doc['coverage']['files'][subject] = 'available'
    store.ingest('srv', 'cli', doc)
    doc['collected_at'] += 1
    doc['coverage']['files'][subject] = 'unavailable'
    store.ingest('srv', 'cli', doc)
    assert len(store.document()['alerts']) == 2


def test_opt_in_file_watch_targets_existing_service_and_preserves_timer(tmp_path, monkeypatch):
    import event_monitor
    calls = []
    monkeypatch.setattr(event_monitor.subprocess, 'run', lambda argv, **kwargs: calls.append(argv))
    event_monitor.file_watch(tmp_path, True)
    unit = tmp_path / 'server-guardian-events-sensor.path'
    assert 'PathChanged=/etc/passwd' in unit.read_text()
    assert 'Unit=server-guardian-events-sensor.service' in unit.read_text()
    assert calls[0][-3:] == ['is-active', '--quiet', 'server-guardian-events-sensor.timer']
    with pytest.raises(FileExistsError):
        event_monitor.file_watch(tmp_path, True)
    event_monitor.file_watch(tmp_path, False)
    assert not unit.exists()
    assert not any('disable' in c and any(a.endswith('.timer') for a in c) for c in calls)


@pytest.mark.parametrize('collect_during_loss', [True, False])
def test_sampled_loss_survives_recovery_before_delivery(tmp_path, monkeypatch, collect_during_loss):
    from event_monitor import OperationalSensor
    from sg00 import event_sensor
    protected = tmp_path / 'protected'
    protected.write_text('original')
    monkeypatch.setattr(event_sensor, 'FILES', (str(protected),))
    obj = OperationalSensor(tmp_path/'agent')
    store = EventStore(tmp_path/'controller/events.sqlite')
    try:
        store.ingest('srv','cli',obj.tick([]))
        protected.unlink()
        vanished = obj.tick([])
        if collect_during_loss:
            store.ingest('srv','cli',vanished)
        obj.tick([])
        protected.write_text('original')
        restored = obj.tick([])
        store.ingest('srv','cli',restored)
        store.ingest('srv','cli',restored)
        doc = store.document()
        assert [r['rule'] for r in doc['alerts']] == ['file_unavailable']
        assert doc['machines'][0]['coverage']['files'][str(protected)] == 'available'
    finally:
        obj.close()
