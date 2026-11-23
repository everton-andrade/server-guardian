import http.client
import re
from threading import Thread
from urllib.parse import urlencode

import pytest

from controller_auth import Auth
from fleet_dashboard import make_server


def test_expiry_logout_and_throttle(tmp_path):
    now = [1000]
    auth = Auth(tmp_path / "private" / "auth.sqlite3", ttl=5, clock=lambda: now[0])
    auth.add_user("reader", "reader", "long-test-password")
    assert auth.login("reader", "wrong") is None
    token = auth.login("reader", "long-test-password")
    assert auth.session(token)["role"] == "reader"
    now[0] += 6
    assert auth.session(token) is None
    token = auth.login("reader", "long-test-password")
    auth.logout(token)
    assert auth.session(token) is None
    for _ in range(5):
        assert auth.login("reader", "wrong") is None
    assert auth.login("reader", "long-test-password") is None
    now[0] += 301
    assert auth.login("reader", "long-test-password")


def test_http_authorization(tmp_path, monkeypatch):
    import fleet_dashboard
    auth = Auth(tmp_path / "private" / "auth.sqlite3")
    for role in ("reader", "operator"):
        auth.add_user(role, role, "long-test-password")
    calls = []
    def fake(*args):
        calls.append(args)
        return dict(group="test", machines=[], rounds=[], recoveries=[]), True
    monkeypatch.setattr(fleet_dashboard, "fleet_document", fake)
    server = make_server([tmp_path / "group.json"], tmp_path / "journal", 0, auth)
    thread = Thread(target=server.serve_forever)
    thread.start()
    def request(method, path, fields=None, cookie=None):
        conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        headers = {"Content-Type":"application/x-www-form-urlencoded"}
        if cookie:
            headers["Cookie"] = cookie
        conn.request(method, path, urlencode(fields) if fields is not None else None, headers)
        response = conn.getresponse()
        result = response.status, dict(response.getheaders()), response.read().decode()
        conn.close()
        return result
    try:
        assert request("GET", "/")[0:1] == (303,)
        assert request("GET", "/0/json")[0] == 303
        cookie = request("POST", "/login", dict(username="reader", password="long-test-password"))[1]["Set-Cookie"]
        page = request("GET", "/", cookie=cookie)[2]
        assert "Auditar grupo" not in page
        csrf = re.search('name="token" value="([^"]+)"', page)[1]
        assert request("POST", "/0/collect", dict(token=csrf), cookie)[0] == 403
        assert not any(len(c) > 2 for c in calls)
        assert request("GET", "/0/json", cookie=cookie)[0] == 200
        cookie = request("POST", "/login", dict(username="operator", password="long-test-password"))[1]["Set-Cookie"]
        assert "HttpOnly" in cookie and "SameSite=Strict" in cookie
        page = request("GET", "/", cookie=cookie)[2]
        csrf = re.search('name="token" value="([^"]+)"', page)[1]
        assert request("POST", "/0/collect", dict(token="wrong"), cookie)[0] == 403
        assert request("POST", "/0/collect", dict(token=csrf), cookie)[0] == 303
        assert request("POST", "/logout", dict(token=csrf), cookie)[0] == 303
        assert request("GET", "/0/json", cookie=cookie)[0] == 303
        with auth.connect() as db:
            assert db.execute("SELECT count(*) FROM audit WHERE actor='reader' AND result='denied'").fetchone()[0] == 1
            assert db.execute("SELECT count(*) FROM audit WHERE actor='operator' AND result='requested'").fetchone()[0] == 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_refuse_exposed_auth_file(tmp_path):
    path = tmp_path / "private" / "auth.sqlite3"
    Auth(path)
    path.chmod(0o644)
    with pytest.raises(ValueError):
        Auth(path)
