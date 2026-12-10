"""Client views preserve server-side approval, role and connection trust boundaries."""

import json
import re
import http.client
from threading import Thread
from urllib.parse import urlencode
import time
import pytest
from client_views import connection_profiles, blocks_view, impact_review
from controller_auth import Auth
from control_catalog import Catalog
import fleet_dashboard


def test_views_explain_impacts_and_keep_experiments_unavailable():
    cards = blocks_view(0, "csrf", [c.declaration for c in Catalog().controls], True)
    assert "Política de senhas" in cards and "aplicação indisponível" in cards
    assert 'name="block"' in cards
    assert 'name="block" value="senhas"' not in cards
    assert "Afeta a administração" in impact_review("SG-03-DMESG")
    assert "<form" not in blocks_view(
        0, "csrf", [c.declaration for c in Catalog().controls], False
    )


def test_profiles_are_admin_prepared_not_web_supplied(tmp_path):
    directory = tmp_path / "connections"
    directory.mkdir(mode=0o700)
    entry = dict(
        name="Server",
        ssh_config="/prepared/ssh",
        known_hosts="/prepared/hosts",
        controller_state="/prepared/controller",
        agent_public="/prepared/agent.json",
    )
    profile = directory / "server.json"
    profile.write_text(json.dumps(entry))
    profile.chmod(0o600)
    assert connection_profiles(directory)["server"] == entry
    profile.chmod(0o644)
    with pytest.raises(ValueError):
        connection_profiles(directory)
    profile.unlink()
    profile.symlink_to(tmp_path / "outside")
    with pytest.raises(ValueError):
        connection_profiles(directory)


def test_web_registration_and_block_membership_are_checked(tmp_path, monkeypatch):
    import fleet_enroll

    calls = []
    auth = Auth(tmp_path / "private/auth.sqlite3")
    auth.add_user("operator", "operator", "long-local-test-password")
    auth.add_user("reader", "reader", "long-local-test-password")
    monkeypatch.setattr(
        fleet_dashboard,
        "fleet_document",
        lambda *a: (
            dict(
                group="test",
                machines=[],
                rounds=[],
                recoveries=[],
                catalog=[c.declaration for c in Catalog().controls],
            ),
            True,
        ),
    )
    monkeypatch.setattr(
        fleet_enroll, "enroll_entry", lambda group, entry: calls.append(entry)
    )
    profiles = tmp_path / "connections"
    profiles.mkdir(mode=0o700)
    profile = profiles / "ready.json"
    profile.write_text(
        json.dumps(
            dict(
                name="Prepared",
                ssh_config="/approved/ssh",
                known_hosts="/approved/hosts",
                controller_state="/approved/controller",
                agent_public="/approved/agent",
            )
        )
    )
    profile.chmod(0o600)
    server = fleet_dashboard.make_server(
        [tmp_path / "group.json"], tmp_path / "journal", 0, auth
    )
    thread = Thread(target=server.serve_forever)
    thread.start()

    def request(method, path, body=None, cookie=None):
        c = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
        h = {"Content-Type": "application/x-www-form-urlencoded"}
        if cookie:
            h["Cookie"] = cookie
        c.request(method, path, urlencode(body) if body else None, h)
        r = c.getresponse()
        data = (r.status, dict(r.getheaders()), r.read().decode())
        c.close()
        return data

    try:
        cookie = request(
            "POST",
            "/login",
            dict(username="operator", password="long-local-test-password"),
        )[1]["Set-Cookie"]
        reader_cookie = request(
            "POST",
            "/login",
            dict(username="reader", password="long-local-test-password"),
        )[1]["Set-Cookie"]
        reader_page = request("GET", "/", cookie=reader_cookie)[2]
        reader_token = re.search('name="token" value="([^"]+)"', reader_page)[1]
        assert (
            request(
                "POST",
                "/0/enroll",
                dict(token=reader_token, profile="ready", name="denied"),
                reader_cookie,
            )[0]
            == 403
        )
        assert not calls
        page = request("GET", "/", cookie=cookie)[2]
        token = re.search('name="token" value="([^"]+)"', page)[1]
        assert "Adicionar uma máquina" in page and "Escolha uma melhoria" in page
        assert (
            request(
                "POST",
                "/0/enroll",
                dict(token="wrong", profile="ready", name="new"),
                cookie,
            )[0]
            == 403
        )
        assert (
            request(
                "POST",
                "/0/enroll",
                dict(token=token, profile="../secret", name="new"),
                cookie,
            )[0]
            == 400
        )
        assert (
            request(
                "POST",
                "/0/plan",
                dict(token=token, block="senhas", control="SG-03-DMESG"),
                cookie,
            )[0]
            == 400
        )
        assert (
            request(
                "POST",
                "/0/enroll",
                dict(token=token, profile="ready", name="new"),
                cookie,
            )[0]
            == 303
        )
        for _ in range(100):
            if calls:
                break
            time.sleep(0.01)
        assert calls[0]["name"] == "new" and calls[0]["ssh_config"] == "/approved/ssh"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
