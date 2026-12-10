from datetime import datetime,timezone
import sqlite3
from concurrent.futures import ThreadPoolExecutor
import pytest
from companies.platform import accounts
from companies.commerce import billing
from companies.commerce.sectors.billing.service import month_after
from companies.commerce.sectors.billing.providers import Charge


@pytest.fixture
def setup(tmp_path):
    service=accounts(tmp_path/'accounts');password='Synthetic-billing-password-only'
    service.bootstrap('owner',password);token=service.auth.login('owner',password)
    org=service.create_organization(token,'Tenant A')['id'];other=service.create_organization(token,'Tenant B')['id']
    service.create_user(token,org,'admin','admin',password)
    tenant=service.auth.login('admin',password,org)
    now=[datetime(2026,1,31,12,tzinfo=timezone.utc)]
    commerce=billing(tmp_path/'commerce',service,fiscal_simulation=True,clock=lambda:now[0])
    return commerce,service,token,tenant,org,other,now,tmp_path


def contract(data):
    b,_,token,_,org,*_=data;b.contract(token,org,9900,5,'2026-01-31');b.tick(token)
    return b.status(token,org)['cycles'][0]


def pay(data):
    cycle=contract(data);b,_,token,_,org,_,now,_=data
    b.payments.settle(cycle['reference'],now[0].isoformat());b.tick(token)
    return b.status(token,org)


def test_paid_cycle_is_idempotent_persistent_and_not_fiscal(setup):
    b,service,token,_,org,_,now,root=setup
    result=pay(setup);b.tick(token);b.tick(token)
    assert result['plan']=='paid' and result['machine_limit']==5
    assert result['cycles'][0]['ends']=='2026-02-28' and result['cycles'][0]['fiscal']=='simulated'
    reopened=billing(root/'commerce',service,fiscal_simulation=True,clock=lambda:now[0]);reopened.tick(token)
    assert len(reopened.status(token,org)['cycles'])==1
    with b.store.transaction() as db:
        assert db.execute('SELECT count(*) FROM sandbox_charges').fetchone()[0]==1
        assert db.execute('SELECT count(*) FROM sandbox_documents').fetchone()[0]==1
    assert result['operational_authorization'] is False and result['recovery_available']


def test_unpaid_and_cross_tenant_cannot_grant_self_plan(setup):
    b,_,token,tenant,org,other,*_=setup
    contract(setup);assert b.status(token,org)['plan']=='free'
    with pytest.raises(PermissionError):b.contract(tenant,org,1,1000,'2026-01-31')
    with pytest.raises(PermissionError):b.tick(tenant)
    with pytest.raises(Exception) as caught:b.status(tenant,other)
    assert type(caught.value).__name__=='SaaSError'
    assert b.status(tenant,org)['mode']=='simulation'


def test_fiscal_not_configured_never_looks_issued(setup):
    b,_,token,_,org,*_=setup
    from companies.commerce.sectors.invoicing.fiscal import NotConfigured
    b.fiscal=NotConfigured();result=pay(setup)
    assert result['plan']=='paid' and result['cycles'][0]['fiscal']=='blocked_configuration'
    assert result['cycles'][0]['fiscal_reference'] is None


def test_calendar_grace_expiry_cancel_and_month_end(setup):
    b,_,token,_,org,_,now,_=setup
    pay(setup);b.cancel(token,org)
    now[0]=datetime(2026,2,28,tzinfo=timezone.utc);assert b.status(token,org)['plan']=='grace'
    now[0]=datetime(2026,3,7,tzinfo=timezone.utc);b.tick(token)
    status=b.status(token,org);assert status['plan']=='free' and status['recovery_available'] and len(status['cycles'])==1
    from datetime import date
    assert month_after(date(2028,1,31),31)==date(2028,2,29)
    assert month_after(date(2028,2,29),31)==date(2028,3,31)
    assert month_after(date(2026,12,31),31)==date(2027,1,31)


def test_timeout_after_provider_accepts_retries_same_key(setup,monkeypatch):
    b,_,token,_,org,*_=setup
    original=b.payments.create;first=[True]
    def uncertain(key,amount):
        value=original(key,amount)
        if first[0]:first[0]=False;raise TimeoutError()
        return value
    monkeypatch.setattr(b.payments,'create',uncertain)
    b.contract(token,org,9900,5,'2026-01-31');b.tick(token)
    assert b.status(token,org)['cycles'][0]['status']=='reconciling'
    b.tick(token)
    assert b.status(token,org)['cycles'][0]['status']=='pending'
    with b.store.transaction() as db:assert db.execute('SELECT count(*) FROM sandbox_charges').fetchone()[0]==1


def test_amount_mismatch_goes_to_review_without_plan_or_invoice(setup,monkeypatch):
    b,_,token,_,org,*_=setup
    cycle=contract(setup)
    monkeypatch.setattr(b.payments,'lookup',lambda reference:Charge(reference,1,'BRL','paid','2026-01-31T12:00:00+00:00'))
    b.tick(token);status=b.status(token,org)
    assert status['plan']=='free' and status['cycles'][0]['status']=='review' and status['cycles'][0]['fiscal']=='not_due'


def test_fiscal_retry_does_not_duplicate_document(setup,monkeypatch):
    b,_,token,_,org,_,now,_=setup;cycle=contract(setup)
    original=b.fiscal.issue;first=[True]
    def uncertain(key,charge):
        value=original(key,charge)
        if first[0]:first[0]=False;raise TimeoutError()
        return value
    monkeypatch.setattr(b.fiscal,'issue',uncertain)
    b.payments.settle(cycle['reference'],now[0].isoformat());b.tick(token)
    assert b.status(token,org)['cycles'][0]['fiscal']=='queued'
    b.tick(token)
    with b.store.transaction() as db:assert db.execute('SELECT count(*) FROM sandbox_documents').fetchone()[0]==1


def test_invalid_schema_and_private_state_refused(tmp_path):
    from companies.commerce.sectors.billing.store import Store
    root=tmp_path/'private';store=Store(root);store.path.chmod(0o644)
    with pytest.raises(ValueError):Store(root)
    store.path.chmod(0o600)
    with sqlite3.connect(store.path) as db:
        db.execute('DROP TABLE commerce_metadata');db.execute('CREATE TABLE commerce_metadata(version INTEGER)');db.execute('INSERT INTO commerce_metadata VALUES(2)')
    with pytest.raises(ValueError):Store(root)


def test_concurrent_workers_do_not_duplicate_charge(setup):
    b,_,token,_,org,*_=setup
    b.contract(token,org,9900,5,'2026-01-31')
    def tick(_):
        try:return b.tick(token)['status']
        except BlockingIOError:return 'other_worker_active'
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes=list(pool.map(tick,range(2)))
    assert 'processed' in outcomes
    with b.store.transaction() as db:
        assert db.execute('SELECT count(*) FROM cycles').fetchone()[0]==1
        assert db.execute('SELECT count(*) FROM sandbox_charges').fetchone()[0]==1


def test_delayed_payment_of_old_cycle_does_not_extend_current_entitlement(setup):
    b,_,token,_,org,_,now,_=setup;cycle=contract(setup)
    now[0]=datetime(2026,5,1,tzinfo=timezone.utc)
    b.payments.settle(cycle['reference'],now[0].isoformat());b.tick(token)
    assert b.status(token,org)['plan']=='free'


def test_changed_terms_bool_amount_and_live_provider_refused(setup):
    b,_,token,_,org,*_=setup;contract(setup)
    with pytest.raises(ValueError):b.contract(token,org,100,5,'2026-01-31')
    with pytest.raises(ValueError):b.contract(token,org,True,5,'2026-01-31')
    from companies.commerce.sectors.billing.service import Billing
    b.payments.mode='live'
    with pytest.raises(ValueError):Billing(b.store.directory,b.accounts,b.payments,b.fiscal)
