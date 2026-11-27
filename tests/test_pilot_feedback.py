"""Pilot feedback stays local, bounded, consented and operator-exported."""

import http.client
import re
from threading import Thread
from urllib.parse import urlencode
import pytest
from controller_auth import Auth
from fleet_dashboard import make_server
from pilot_feedback import Feedback, render


def entry():
    return dict(
        task="auditar",
        outcome="ajuda",
        rating="3",
        confusing="<script>alert(1)</script>",
        useful="Relatório",
        next="Cadastro",
        consent="yes",
    )


def test_feedback_survives_reopen_without_identity_and_escapes_html(tmp_path):
    auth = Auth(tmp_path / "private/auth.sqlite")
    f = Feedback(auth)
    f.submit(entry())
    d = Feedback(Auth(auth.path)).export()
    assert len(d["feedback"]) == 1
    row = d["feedback"][0]
    assert not {"actor", "username", "ip", "email", "token"} & row.keys()
    page = render("csrf", "", True, f)
    assert "<script>alert" not in page and "&lt;script&gt;" in page
    assert auth.path.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize(
    "update",
    [
        dict(consent="no"),
        dict(rating="6"),
        dict(confusing="x" * 301),
        dict(command="run"),
    ],
)
def test_invalid_feedback_is_not_saved(tmp_path, update):
    f = Feedback(Auth(tmp_path / "private/auth.sqlite"))
    with pytest.raises(ValueError):
        f.submit(dict(entry(), **update))
    assert f.export()["feedback"] == []


def test_http_feedback_requires_session_csrf_and_operator_for_export(tmp_path):
    auth = Auth(tmp_path / "private/auth.sqlite")
    auth.add_user("reader", "reader", "test-password-long")
    auth.add_user("operator", "operator", "test-password-long")
    server = make_server([], tmp_path / "journal", 0, auth)
    thread = Thread(target=server.serve_forever)
    thread.start()

    def req(method, path, data=None, cookie=None):
        c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        if cookie:
            headers["Cookie"] = cookie
        c.request(method, path, urlencode(data) if data else None, headers)
        r = c.getresponse()
        result = r.status, dict(r.getheaders()), r.read().decode()
        c.close()
        return result

    try:
        assert req("GET", "/feedback")[0] == 303
        cookie = req(
            "POST", "/login", dict(username="reader", password="test-password-long")
        )[1]["Set-Cookie"]
        page = req("GET", "/feedback", cookie=cookie)[2]
        token = re.search('name="token" value="([^"]+)"', page)[1]
        assert req("POST", "/feedback", dict(entry(), token="wrong"), cookie)[0] == 403
        assert req("POST", "/feedback", dict(entry(), token=token), cookie)[0] == 303
        assert req("GET", "/feedback/export", cookie=cookie)[0] == 403
        assert "alert(1)" not in req("GET", "/feedback", cookie=cookie)[2]
        cookie = req(
            "POST", "/login", dict(username="operator", password="test-password-long")
        )[1]["Set-Cookie"]
        assert req("GET", "/feedback/export", cookie=cookie)[0] == 200
        assert len(Feedback(auth).export()["feedback"]) == 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
