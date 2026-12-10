from concurrent.futures import ThreadPoolExecutor
import json
import pytest
from tools.saas import SaaS, SaaSError

PASSWORD = 'only-a-synthetic-test-password'


def login(s,org,name='admin'):
    token=s.auth.login(name,PASSWORD,org);assert token
    return token


def test_scoped_login_and_cross_organization_access(tenants):
    s,owner,_,a,b,admin_a,admin_b=tenants
    ta=login(s,a);tb=login(s,b)
    assert s.whoami(ta)['id']==admin_a['id'] and s.whoami(tb)['id']==admin_b['id']
    assert s.auth.login('admin',PASSWORD) is None
    assert len(s.organizations(ta)['items'])==1
    for operation in (lambda:s.organization(ta,b),lambda:s.users(ta,b),lambda:s.events(ta,b),
                      lambda:s.create_user(ta,b,'attacker','admin',PASSWORD),
                      lambda:s.set_role(ta,b,admin_b['id'],'reader'),
                      lambda:s.set_user_active(ta,b,admin_b['id'],False),
                      lambda:s.reset_password(ta,b,admin_b['id'],PASSWORD)):
        with pytest.raises(SaaSError) as exc:operation()
        assert exc.value.code=='not_found_or_forbidden'
    # A valid own organization cannot be used to mutate a foreign user ID.
    with pytest.raises(SaaSError):s.set_role(ta,a,admin_b['id'],'reader')
    assert s.whoami(tb)['role']=='admin'
    assert all(r['organization_id']==a for r in s.events(ta)['items'])


@pytest.mark.parametrize('role',['reader','operator'])
def test_low_privilege_users_cannot_administer_or_escalate(tenants,role):
    s,owner,_,a,b,_,_=tenants
    target=s.create_user(owner,a,'staff',role,PASSWORD);token=login(s,a,'staff')
    assert s.organization(token,a)['id']==a
    for operation in (lambda:s.create_organization(token,'Forbidden'),
                      lambda:s.create_user(token,a,'extra','admin',PASSWORD),
                      lambda:s.set_role(token,a,target['id'],'admin'),
                      lambda:s.set_organization_active(token,a,False),
                      lambda:s.users(token,a),lambda:s.events(token)):
        with pytest.raises(SaaSError):operation()
    assert s.whoami(token)['role']==role


def test_only_platform_can_suspend_and_old_sessions_do_not_revive(tenants):
    s,owner,_,a,_,_,_=tenants;token=login(s,a)
    with pytest.raises(SaaSError):s.set_organization_active(token,a,False)
    s.set_organization_active(owner,a,False)
    assert s.auth.login('admin',PASSWORD,a) is None
    with pytest.raises(SaaSError):s.whoami(token)
    s.set_organization_active(owner,a,True)
    with pytest.raises(SaaSError):s.whoami(token)
    assert login(s,a)


def test_user_disable_reset_and_role_change_revoke_sessions(tenants):
    s,owner,_,a,_,_,_=tenants
    user=s.create_user(owner,a,'staff','operator',PASSWORD);token=login(s,a,'staff')
    s.set_user_active(owner,a,user['id'],False)
    with pytest.raises(SaaSError):s.whoami(token)
    assert s.auth.login('staff',PASSWORD,a) is None
    s.set_user_active(owner,a,user['id'],True);token=login(s,a,'staff')
    s.set_role(owner,a,user['id'],'reader')
    with pytest.raises(SaaSError):s.whoami(token)
    token=login(s,a,'staff');s.reset_password(owner,a,user['id'],'different-synthetic-password')
    with pytest.raises(SaaSError):s.whoami(token)
    assert s.auth.login('staff',PASSWORD,a) is None
    assert s.auth.login('staff','different-synthetic-password',a)


def test_last_admin_cannot_be_removed_even_with_platform_session(tenants):
    s,owner,_,a,_,admin,_=tenants
    for operation in (lambda:s.set_user_active(owner,a,admin['id'],False),lambda:s.set_role(owner,a,admin['id'],'reader')):
        with pytest.raises(SaaSError) as exc:operation()
        assert exc.value.code=='last_admin'
    token=login(s,a)
    with pytest.raises(SaaSError):s.set_role(token,a,admin['id'],'reader')


def test_duplicate_and_invalid_registration_are_atomic(tenants):
    s,owner,_,a,_,_,_=tenants
    before=s.users(owner,a)['items']
    with pytest.raises(SaaSError):s.create_user(owner,a,'ADMIN','reader',PASSWORD)
    with pytest.raises(SaaSError):s.create_user(owner,a,'bad\nname','reader',PASSWORD)
    with pytest.raises(SaaSError):s.create_user(owner,a,'good','platform_admin',PASSWORD)
    assert s.users(owner,a)['items']==before
    with pytest.raises(SaaSError):s.create_organization(owner,'CLIENTE A')
    assert len(s.organizations(owner)['items'])==2
    dumped=json.dumps(s.users(owner,a))
    assert 'password' not in dumped and 'salt' not in dumped


def test_concurrent_duplicate_registration_has_one_winner(tenants):
    s,owner,_,a,_,_,_=tenants
    def create(_):
        client=SaaS(s.store.directory,clock=s.auth.clock)
        try:client.create_user(owner,a,'duplicate','reader',PASSWORD);return True
        except SaaSError as exc:assert exc.code=='conflict';return False
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(create,range(2)))
    assert results.count(True)==1
    assert len([u for u in s.users(owner,a)['items'] if u['name']=='duplicate'])==1


def test_concurrent_admin_removal_keeps_one_active_administrator(tenants):
    s,owner,_,a,_,first,_=tenants;second=s.create_user(owner,a,'second','admin',PASSWORD)
    def disable(target):
        client=SaaS(s.store.directory,clock=s.auth.clock)
        try:client.set_user_active(owner,a,target,False);return True
        except SaaSError as exc:assert exc.code=='last_admin';return False
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(disable,[first['id'],second['id']]))
    assert results.count(True)==1
    assert sum(u['active'] and u['role']=='admin' for u in s.users(owner,a)['items'])==1


def test_injected_ids_do_not_change_scope(tenants):
    s,_,_,a,b,_,_=tenants;token=login(s,a)
    for identifier in ("' OR 1=1 --",b,None,{}):
        with pytest.raises(SaaSError):s.organization(token,identifier)
    assert s.organization(token,a)['id']==a


def test_audited_changes_never_log_passwords_or_tokens(tenants):
    s,owner,_,a,_,_,_=tenants
    admin=login(s,a);user=s.create_user(admin,a,'staff','reader',PASSWORD)
    s.reset_password(admin,a,user['id'],'a-new-synthetic-secret')
    s.set_user_active(admin,a,user['id'],False)
    events=s.events(owner)['items'];actions={r['action'] for r in events}
    assert {'organization_created','user_created','user_password_reset','user_disabled'}<=actions
    text=json.dumps(events)
    for secret in (PASSWORD,'a-new-synthetic-secret',owner,admin):assert secret not in text


def test_invalid_cursor_is_rejected_before_database_binding(tenants):
    s,owner,_,a,_,_,_=tenants
    for operation in (lambda:s.organizations(owner,'\ud800'),lambda:s.users(owner,a,'\ud800')):
        with pytest.raises(SaaSError) as exc:operation()
        assert exc.value.code=='invalid_input'
