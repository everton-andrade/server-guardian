"""Headless views, operator authorization and compatibility of the event CLI."""
import io
import json
import time
from uuid import uuid4

import pytest
from controller_auth import Auth
from event_cli import plain
from event_monitor import main
from security_events import EventStore


@pytest.fixture
def case(tmp_path):
    store = EventStore(tmp_path / 'security-events.sqlite')
    now = int(time.time())
    batch = dict(schema=1, epoch=str(uuid4()), capacity=64, next_seq=2, collected_at=now,
                 coverage=dict(journal='available', files={'/etc/example': 'available'}, administrators='available', listeners='available'),
                 events=[dict(seq=1, at=now, kind='file_changed', subject='/etc/example', info='Alteração observada.')])
    store.ingest('server-a', 'Debian CLI', batch)
    auth = Auth(tmp_path / 'auth.sqlite')
    for role in ['reader', 'operator']:
        auth.add_user(role, role, 'strong-test-password')
    return store, auth, ['--journal', str(tmp_path / 'journal.sqlite')]


def test_status_human_json_and_attention(case, capsys):
    store, _, flags = case
    assert main(['status', *flags]) == 0
    text = capsys.readouterr().out
    assert 'Debian CLI' in text and 'disponível' in text and 'Alertas abertos: 1' in text
    assert main(['status', *flags, '--format', 'json', '--check']) == 2
    doc = json.loads(capsys.readouterr().out)
    assert doc['attention_required'] and doc['open_alerts'] == 1
    store.acknowledge(store.document()['alerts'][0]['id'], 'operator')
    assert main(['status', *flags, '--check']) == 0


def test_no_sources_no_false_clean(tmp_path, capsys):
    assert main(['status', '--journal', str(tmp_path / 'journal.sqlite'), '--check']) == 2
    assert 'Nenhuma coleta' in capsys.readouterr().out


def test_partial_and_stale_sources(case, capsys):
    store, _, flags = case
    store.acknowledge(store.document()['alerts'][0]['id'], 'operator')
    with store.connect() as db:
        db.execute('UPDATE machines SET coverage=?', (json.dumps(dict(journal='partial: page limit')),))
    assert main(['status', *flags, '--check']) == 2
    assert 'parcial' in capsys.readouterr().out
    store.failure('server-a', 'Debian CLI')
    assert main(['status', *flags, '--check']) == 2
    assert 'desatualizada' in capsys.readouterr().out


def test_filter_alerts_and_full_ids(case, capsys):
    store, _, flags = case
    alert = store.document()['alerts'][0]
    assert main(['alerts', *flags, '--machine', 'Debian CLI']) == 0
    text = capsys.readouterr().out
    assert alert['id'] in text and alert['advice'] in text
    assert main(['alerts', *flags, '--severity', 'high', '--format', 'json']) == 0
    assert json.loads(capsys.readouterr().out)['records'] == []
    assert main(['alerts', *flags, '--machine', 'missing']) == 2


def test_ambiguous_display_name_rejected(case, capsys):
    store, _, flags = case
    store.failure('server-b', 'Debian CLI')
    assert main(['status', *flags, '--machine', 'Debian CLI']) == 2
    assert 'ambíguo' in capsys.readouterr().err
    assert main(['status', *flags, '--machine', 'server-a']) == 0


def test_filter_before_limit(case, capsys):
    store, _, flags = case
    with store.connect() as db:
        for seq in range(210):
            db.execute('INSERT INTO events VALUES (?,?,?,?,?,?,?)', ('other', 'epoch', seq, int(time.time()) + 1, 'sensor_started', 'sensor', 'baseline'))
    assert main(['events', *flags, '--machine', 'server-a', '--limit', '1', '--format', 'json']) == 0
    doc = json.loads(capsys.readouterr().out)
    assert len(doc['records']) == 1 and doc['records'][0]['server'] == 'server-a'


@pytest.mark.parametrize('role,password,code', [('reader', 'strong-test-password', 3), ('operator', 'wrong-password', 3), ('operator', 'strong-test-password', 0)])
def test_ack_role_password_audit_and_logout(case, monkeypatch, capsys, role, password, code):
    store, auth, flags = case
    alert = store.document()['alerts'][0]
    monkeypatch.setattr('sys.stdin', io.StringIO(password + '\n'))
    assert main(['ack', *flags, '--auth-db', str(auth.path), '--user', role, '--alert', alert['id'], '--password-stdin', '--format', 'json']) == code
    result = capsys.readouterr()
    assert password not in result.out + result.err
    current = store.document()['alerts'][0]
    assert (current['state'] == 'acknowledged') == (code == 0)
    with auth.connect() as db:
        assert db.execute('SELECT count(*) FROM sessions').fetchone()[0] == 0
        if role == 'reader':
            assert db.execute("SELECT count(*) FROM audit WHERE action='acknowledge_cli' AND result='denied'").fetchone()[0] == 1


def test_ack_prompt_idempotence_not_found_and_scope(case, monkeypatch, capsys):
    store, auth, flags = case
    alert = store.document()['alerts'][0]
    monkeypatch.setattr('event_cli.getpass.getpass', lambda prompt: 'strong-test-password')
    args = ['ack', *flags, '--auth-db', str(auth.path), '--user', 'operator', '--alert', alert['id']]
    assert main(args) == 0
    assert main(args) == 0
    assert 'já tinha' in capsys.readouterr().out
    assert store.document()['alerts'][0]['actor'] == 'operator'
    assert main(args[:-1] + ['0' * 64]) == 4
    store.failure('server-b', 'Other')
    assert main([*args, '--machine', 'server-b']) == 4


def test_export_legacy_schema_unchanged(case, capsys):
    _, _, flags = case
    assert main(['export', *flags]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert doc['schema'] == 1 and 'machines' in doc and 'events' in doc and 'action' not in doc


def test_terminal_injection_is_escaped(case, capsys):
    store, _, flags = case
    with store.connect() as db:
        db.execute('UPDATE machines SET name=?', ('vm\x1b[2J\r\u202efile',))
    assert main(['status', *flags]) == 0
    text = capsys.readouterr().out
    assert '\x1b' not in text and '\r' not in text and '\u202e' not in text
    assert '\\u001b' in text and '\\u202e' in text
    assert plain('a\nb') == 'a\\u000ab'


@pytest.mark.parametrize('args', [['events', '--limit', '0'], ['events', '--limit', '201'], ['alerts', '--check']])
def test_invalid_options(args):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2


def test_missing_auth_and_journal(case):
    _, auth, flags = case
    assert main(['alerts']) == 2
    assert main(['ack', *flags, '--alert', 'bad']) == 2
    assert main(['ack', *flags, '--auth-db', str(auth.path.parent / 'missing'), '--user', 'operator', '--alert', '0' * 64]) == 2
