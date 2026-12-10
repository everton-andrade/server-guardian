from pathlib import Path
import sqlite3

from fleet import probe, report
from orchestrator import Journal


def test_package_change_then_missing_vm(tmp_path):
    journal = Journal(tmp_path / "state" / "journal.db")
    target = {"name": "api", "server_id": "a"}
    for run, version in [("one", "1"), ("two", "2"), ("three", None)]:
        journal.create(run, target)
        journal.transition(run, "api", "planned", "running")
        if version is None:
            journal.transition(run, "api", "running", "pending_reconciliation")
        else:
            inventory = {"fleet": {"packages": {"items": ["demo="+version]}}}
            response = {"agent_version": "1", "result": {"inventory": inventory}}
            journal.transition(run, "api", "running", "success", response=response)
    machine, = report(journal, [target], 24)
    assert machine["status"] == "pending"
    assert machine["history"][1]["changes"]["packages"] == {
        "added": ["demo=2"], "removed": ["demo=1"]}
    assert machine["last_verified_audit"] == machine["history"][1]["time"]


def test_sqlite_readonly(tmp_path):
    path = tmp_path / "db"
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE demo (value INTEGER)")
    assert probe({"type": "sqlite", "target": str(path)})
    assert probe({"type": "dns", "target": "localhost"})


def test_http_health_responds(tmp_path):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(204)
            self.end_headers()

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.handle_request, daemon=True)
        thread.start()
        assert probe({"type": "http", "target": f"http://127.0.0.1:{server.server_port}/health"})
        thread.join(5)


def test_tls_checks_identity_and_trust(tmp_path, monkeypatch):
    import ssl
    import subprocess
    from http.server import HTTPServer, BaseHTTPRequestHandler
    from threading import Thread

    cert, key = tmp_path / "cert.pem", tmp_path / "key.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-days", "1", "-subj", "/CN=localhost", "-addext",
                    "subjectAltName=DNS:localhost", "-keyout", str(key), "-out", str(cert)],
                   capture_output=True, check=True)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    with HTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler) as server:
        server.socket = ctx.wrap_socket(server.socket, server_side=True)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            monkeypatch.setenv("SSL_CERT_FILE", str(cert))
            assert probe({"type": "tls", "target": "localhost", "port": server.server_port})
            import pytest
            with pytest.raises(ssl.SSLCertVerificationError):
                probe({"type": "tls", "target": "127.0.0.1", "port": server.server_port})
        finally:
            server.shutdown()
            thread.join()
