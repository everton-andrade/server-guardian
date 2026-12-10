import pytest
from tools.saas import SaaS

PASSWORD = 'only-a-synthetic-test-password'


@pytest.fixture
def app(tmp_path):
    now = [1000.0]
    service = SaaS(tmp_path/'state', clock=lambda: now[0], session_ttl=30)
    service.bootstrap('owner',PASSWORD)
    token = service.auth.login('owner',PASSWORD)
    return service, token, now


@pytest.fixture
def tenants(app):
    service, owner, now = app
    a = service.create_organization(owner,'Cliente A')['id']
    b = service.create_organization(owner,'Cliente B')['id']
    admin_a = service.create_user(owner,a,'admin','admin',PASSWORD)
    admin_b = service.create_user(owner,b,'admin','admin',PASSWORD)
    return service, owner, now, a, b, admin_a, admin_b
