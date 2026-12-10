import json
import sqlite3
import pytest
from tools.saas import SaaS, SaaSError
from tools.saas.authentication import token_hash

PASSWORD = 'only-a-synthetic-test-password'


def test_bootstrap_once_and_reopen(app):
    s, token, now = app
    with pytest.raises(SaaSError,match='inicializada'):
        s.bootstrap('other',PASSWORD)
    assert SaaS(s.store.directory,clock=lambda: now[0]).whoami(token)['role']=='platform_admin'


def test_passwords_and_session_tokens_are_not_stored_as_plaintext(app):
    s, token, _ = app
    with s.store.transaction() as db:
        row=db.execute('SELECT salt,password FROM users').fetchone()
        assert row['password']!=PASSWORD.encode() and len(row['salt'])==16
        assert db.execute('SELECT hash FROM sessions').fetchone()[0]==token_hash(token)
        events=json.dumps([dict(r) for r in db.execute('SELECT * FROM audit')])
    assert PASSWORD not in events and token not in events
    assert PASSWORD.encode() not in s.store.path.read_bytes() and token.encode() not in s.store.path.read_bytes()


def test_throttle_boundary_expiry_and_revocation(app):
    s, owner, now = app
    for _ in range(5):assert s.auth.login('owner','wrong-password') is None
    assert s.auth.login('owner',PASSWORD) is None
    now[0]+=300
    token=s.auth.login('owner',PASSWORD);assert token
    s.auth.logout(token)
    with pytest.raises(SaaSError):s.whoami(token)
    token=s.auth.login('owner',PASSWORD);now[0]+=30
    with pytest.raises(SaaSError):s.whoami(token)


def test_local_recovery_revokes_old_sessions_and_clears_lockout(app):
    s, old, _ = app
    for _ in range(5):s.auth.login('owner','wrong')
    s.recover_platform('owner','a-new-synthetic-password')
    with pytest.raises(SaaSError):s.whoami(old)
    assert s.auth.login('owner',PASSWORD) is None
    assert s.auth.login('owner','a-new-synthetic-password')


@pytest.mark.parametrize('password', ['', 'short', 'x'*1025, 'x'*12+'\x00', ' '*12, 'valid-password\n', 'password-with-\ud800'])
def test_invalid_passwords_do_not_create_accounts(tmp_path,password):
    s=SaaS(tmp_path/'state')
    with pytest.raises(SaaSError):s.bootstrap('owner',password)
    with s.store.transaction() as db:assert db.execute('SELECT count(*) FROM users').fetchone()[0]==0


def test_unsafe_files_and_symlinks_are_refused(tmp_path):
    state=tmp_path/'state';s=SaaS(state);s.store.path.chmod(0o644)
    with pytest.raises(SaaSError):SaaS(state)
    s.store.path.chmod(0o600)
    link=tmp_path/'alias';link.symlink_to(state,target_is_directory=True)
    with pytest.raises(SaaSError):SaaS(link)


def test_unknown_schema_is_not_silently_reinitialized(tmp_path):
    state=tmp_path/'state';state.mkdir(mode=0o700);path=state/'saas.sqlite3'
    with sqlite3.connect(path) as db:db.execute('CREATE TABLE metadata(version INTEGER)');db.execute('INSERT INTO metadata VALUES (2)')
    path.chmod(0o600)
    with pytest.raises(SaaSError):SaaS(state)
    with sqlite3.connect(path) as db:assert db.execute('SELECT version FROM metadata').fetchone()[0]==2


def test_schema_one_password_format_remains_compatible():
    # Persisted schema-1 credentials depend on the existing Controller KDF parameters.
    from tools.controller_auth import password_hash
    assert password_hash('synthetic-compatibility-vector',bytes(range(16))).hex()=='b3a6d81eaff1c2b3f5ac2170a9b6361b84b26af9191310abfb57f695b753f7bb'


def test_state_cannot_be_created_inside_source_code(tmp_path,monkeypatch):
    import tools.saas.storage as storage
    source=tmp_path/'source';source.mkdir(mode=0o700)
    monkeypatch.setattr(storage,'CODE_ROOT',source)
    with pytest.raises(SaaSError,match='fora da pasta do código'):
        SaaS(source/'state')
    assert not (source/'state').exists()
