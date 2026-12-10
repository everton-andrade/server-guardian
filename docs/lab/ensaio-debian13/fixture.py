"""Fixture local, sem dependências de rede. Executar como usuário do laboratório."""
import hashlib
import hmac
import json
import secrets
import sqlite3
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

root = Path.home() / ".guardian-comparativo"
db = root / "pedidos.db"
key = root / "client-token"
rows = [(i, "loja-exemplo", 1000 + i * 7) for i in range(1, 101)]


def digest(records):
    return hashlib.sha256(json.dumps(records).encode()).hexdigest()


class API(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            code, body = 200, {"ready": True}
        elif self.path != "/pedidos":
            code, body = 404, {}
        elif not hmac.compare_digest(self.headers.get("Authorization", ""), "Bearer " + key.read_text()):
            code, body = 401, {}
        else:
            with sqlite3.connect(db) as con:
                body = con.execute("select * from pedidos order by id").fetchall()
            code = 200
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())


def get(path, auth=None):
    req = Request("http://127.0.0.1:18766" + path)
    if auth:
        req.add_header("Authorization", "Bearer " + auth)
    try:
        with urlopen(req, timeout=5) as res:
            return res.status, json.load(res)
    except HTTPError as exc:
        return exc.code, json.load(exc)


def probe():
    health = get("/health")
    anonymous = get("/pedidos")
    invalid = get("/pedidos", "fixture-invalida")
    status, data = get("/pedidos", key.read_text())
    with sqlite3.connect(db) as con, sqlite3.connect(":memory:") as restored:
        con.backup(restored)
        restored_rows = restored.execute("select * from pedidos order by id").fetchall()
    checks = {
        "health": health == (200, {"ready": True}),
        "anonymous_denied": anonymous == (401, {}),
        "invalid_token_denied": invalid == (401, {}),
        "authenticated_data": status == 200 and digest(data) == digest(rows),
        "restored_data": restored_rows == rows,
    }
    print(json.dumps(dict(checks=checks, rows=len(data), sha256=digest(data),
                          anonymous_status=anonymous[0], invalid_status=invalid[0])))
    return int(not all(checks.values()))


if __name__ == "__main__":
    if sys.argv[1] == "init":
        root.mkdir(mode=0o700)
        key.write_text(secrets.token_urlsafe(32))
        key.chmod(0o600)
        with sqlite3.connect(db) as con:
            con.execute("create table pedidos(id integer primary key, loja text, centavos integer)")
            con.executemany("insert into pedidos values(?,?,?)", rows)
    elif sys.argv[1] == "serve":
        HTTPServer(("127.0.0.1", 18766), API).serve_forever()
    elif sys.argv[1] == "probe":
        sys.exit(probe())
