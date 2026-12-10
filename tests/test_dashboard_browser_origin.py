"""Browser form navigation must retain a verifiable same-origin Origin."""
import http.client
from threading import Thread
from urllib.parse import urlencode

import pytest

from controller_auth import Auth
from fleet_dashboard import make_server


@pytest.fixture
def dashboard(tmp_path):
    auth = Auth(tmp_path / 'private/auth.sqlite')
    auth.add_user('reader', 'reader', 'long-test-password')
    server = make_server([], tmp_path / 'journal', 0, auth)
    thread = Thread(target=server.serve_forever)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def request(server, method, origin=None):
    connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
    headers = {'Content-Type': 'application/x-www-form-urlencoded'}
    if origin is not None:
        headers['Origin'] = origin
    body = urlencode(dict(username='reader', password='long-test-password')) if method == 'POST' else None
    connection.request(method, '/login', body, headers)
    response = connection.getresponse()
    result = response.status, dict(response.getheaders())
    response.read()
    connection.close()
    return result


def test_same_origin_browser_form_policy_and_session(dashboard):
    # no-referrer can make navigation POSTs send Origin: null in real browsers.
    status, headers = request(dashboard, 'GET')
    assert status == 200
    assert headers['Referrer-Policy'] == 'same-origin'
    status, headers = request(dashboard, 'POST', 'http://127.0.0.1:' + str(dashboard.server_port))
    assert status == 303
    assert 'HttpOnly' in headers['Set-Cookie']
    assert 'SameSite=Strict' in headers['Set-Cookie']


@pytest.mark.parametrize('origin', ['null', 'http://foreign.invalid'])
def test_opaque_and_cross_origin_form_posts_remain_denied(dashboard, origin):
    assert request(dashboard, 'POST', origin)[0] == 403
