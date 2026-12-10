from concurrent.futures import ThreadPoolExecutor
import os
import shutil
import sqlite3

import pytest
from tools.saas import SaaS, SaaSError

PASSWORD='only-a-synthetic-test-password'


def test_concurrent_bootstrap_has_one_platform_administrator(tmp_path):
    state=tmp_path/'state'
    def bootstrap(name):
        s=SaaS(state)
        try:s.bootstrap(name,PASSWORD);return True
        except SaaSError as exc:assert exc.code=='already_initialized';return False
    with ThreadPoolExecutor(max_workers=2) as pool:result=list(pool.map(bootstrap,['one','two']))
    assert result.count(True)==1
    with SaaS(state).store.transaction() as db:assert db.execute("SELECT count(*) FROM users WHERE role='platform_admin'").fetchone()[0]==1


def test_consistent_sqlite_snapshot_restores_data_and_recovery_revokes_every_session(tenants,tmp_path):
    s,owner,now,a,b,_,_=tenants
    old_tenant=s.auth.login('admin',PASSWORD,a)
    snapshot=tmp_path/'snapshot.sqlite3';fd=os.open(snapshot,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    with sqlite3.connect(s.store.path) as source,sqlite3.connect(snapshot) as target:source.backup(target)
    s.create_organization(owner,'After snapshot')
    restored=tmp_path/'restored';restored.mkdir(mode=0o700);shutil.copyfile(snapshot,restored/'saas.sqlite3');(restored/'saas.sqlite3').chmod(0o600)
    recovered=SaaS(restored,clock=lambda:now[0]);recovered.recover_platform('owner','new-synthetic-recovery-secret')
    for token in (owner,old_tenant):
        with pytest.raises(SaaSError):recovered.whoami(token)
    fresh=recovered.auth.login('owner','new-synthetic-recovery-secret')
    assert {o['id'] for o in recovered.organizations(fresh)['items']}=={a,b}
    assert recovered.auth.login('admin',PASSWORD,a)
    assert any(e['action']=='local_platform_recovery' for e in recovered.events(fresh)['items'])


def test_scoped_names_do_not_grant_membership_in_other_tenant(tenants):
    s,owner,_,a,b,_,_=tenants;s.create_user(owner,a,'only-a','reader',PASSWORD)
    assert s.auth.login('only-a',PASSWORD,a)
    assert s.auth.login('only-a',PASSWORD,b) is None
