"""Authenticated checks fail closed on redirects, data changes and unsafe files."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import pytest
from application_probe import contains, json_probe, private_headers


@pytest.fixture
def endpoint():
    observed = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/redirect":
                self.send_response(302)
                self.send_header("Location", "/leak")
                self.end_headers()
                return
            observed.append(self.headers.get("Authorization"))
            body = (
                b"x" * 65537
                if self.path == "/large"
                else json.dumps(
                    dict(id="order", total_cents=5000, status="paid")
                ).encode()
            )
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield "http://127.0.0.1:" + str(server.server_port), observed
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


def test_json_data_and_private_auth(endpoint, tmp_path):
    url, observed = endpoint
    path = tmp_path / "headers.json"
    path.write_text(json.dumps({"Authorization": "Bearer synthetic"}))
    path.chmod(0o600)
    spec = dict(
        type="http_json",
        target=url,
        headers_file=str(path),
        expect={"total_cents": 5000, "status": "paid"},
    )
    assert json_probe(spec)
    assert observed == ["Bearer synthetic"]
    assert not json_probe(dict(spec, expect={"total_cents": 1}))
    assert not json_probe(dict(spec, target=url + "/large"))
    with pytest.raises(Exception):
        json_probe(dict(spec, target=url + "/redirect"))
    assert len(observed) == 3
    path.chmod(0o644)
    with pytest.raises(ValueError):
        private_headers(path)


def test_secret_file_rejects_symlink_directory_and_oversize(tmp_path):
    target = tmp_path / "target"
    target.write_text("{}")
    target.chmod(0o600)
    link = tmp_path / "link"
    link.symlink_to(target)
    with pytest.raises(OSError):
        private_headers(link)
    with pytest.raises((OSError, ValueError)):
        private_headers(tmp_path)
    target.write_text(" " * 8193)
    with pytest.raises(ValueError):
        private_headers(target)


def test_strict_json_expectations():
    assert contains({"nested": {"a": 1, "b": 2}}, {"nested": {"a": 1}})
    assert not contains({"a": True}, {"a": 1})
    assert not contains({"a": 1}, {"a": 1.0})


def test_json_probe_rejects_empty_expectation_and_url_credentials():
    with pytest.raises(ValueError):
        json_probe(dict(target="http://127.0.0.1/", expect={}))
    with pytest.raises(ValueError):
        json_probe(dict(target="http://user:secret@127.0.0.1/", expect={"ok": True}))


@pytest.mark.parametrize("host", ["192.0.2.2", "[2001:db8::2]", "api.example.test"])
def test_remote_plaintext_rejected_before_reading_private_headers(host):
    with pytest.raises(ValueError, match="require HTTPS"):
        json_probe(dict(target=f"http://{host}/", expect={"ok": True},
                        headers_file="/absent/private-headers.json"))


def test_private_loopback_probe_ignores_outbound_proxy(endpoint, tmp_path, monkeypatch):
    url, observed = endpoint
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:1")
    monkeypatch.setenv("no_proxy", "")
    monkeypatch.delenv("NO_PROXY", raising=False)
    headers = tmp_path / "headers.json"
    headers.write_text(json.dumps({"Authorization": "Bearer synthetic"}))
    headers.chmod(0o600)
    assert json_probe(dict(target=url, headers_file=headers, expect={"status": "paid"}))
    assert observed == ["Bearer synthetic"]
