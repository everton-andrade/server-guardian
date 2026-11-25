"""Non-destructive HTTP/SQL acceptance with resumable state and human reports."""

import argparse
import hashlib
import hmac
import html
import json
import os
import platform
from datetime import datetime, timezone
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import httpx

from .db import Database


class Acceptance:
    def __init__(self, url, credentials, secret, state, database=None):
        self.client = httpx.Client(base_url=url, timeout=15)
        self.credentials = credentials
        self.secret = secret
        self.state = state
        self.database = database
        self.checks = []
        self.latencies = []
        self.database_observation = {}

    def call(self, method, path, body=None, key=None, who="alpha", expected=200):
        headers = {"Authorization": "Bearer " + self.credentials[who]["token"]}
        if method == "POST":
            headers["Idempotency-Key"] = key or str(uuid4())
        start = time.monotonic()
        response = self.client.request(method, path, json=body, headers=headers)
        self.latencies.append(round((time.monotonic() - start) * 1000, 2))
        if response.status_code != expected:
            raise AssertionError(
                f"{method} {path}: expected {expected}, got {response.status_code}"
            )
        return response.json()

    def check(self, name, operation):
        start = time.monotonic()
        try:
            operation()
            result = dict(name=name, status="passed")
        except Exception as exc:
            # Exception text can contain connection information: record only its type.
            result = dict(name=name, status="failed", error=type(exc).__name__)
            if isinstance(exc, AssertionError):
                result["reason"] = (
                    str(exc)[:300] or "Invariante esperada não foi preservada"
                )
        result["duration_ms"] = round((time.monotonic() - start) * 1000, 2)
        self.checks.append(result)
        return result["status"] == "passed"

    def create_baseline(self):
        customer = self.call(
            "POST", "/v1/customers", {"name": "Guardian synthetic customer"}
        )
        product = self.call(
            "POST", "/v1/products", {"name": "Synthetic service", "price_cents": 2500}
        )
        order = self.call(
            "POST",
            "/v1/orders",
            dict(customer_id=customer["id"], product_id=product["id"], quantity=2),
        )
        key = str(uuid4())
        payment = self.call(
            "POST",
            "/v1/orders/" + order["id"] + "/payments",
            {"simulation": "approved"},
            key=key,
        )
        order = self.call("GET", "/v1/orders/" + order["id"])
        assert order["status"] == "paid" and order["total_cents"] == 5000
        self.state.update(
            customer=customer,
            product=product,
            order=order,
            payment=payment,
            payment_key=key,
        )

    def verify_baseline(self):
        for name, table in [
            ("customer", "customers"),
            ("product", "products"),
            ("order", "orders"),
            ("payment", "payments"),
        ]:
            expected = self.state[name]
            assert self.call("GET", "/v1/" + table + "/" + expected["id"]) == expected
        payment = self.call(
            "POST",
            "/v1/orders/" + self.state["order"]["id"] + "/payments",
            {"simulation": "approved"},
            key=self.state["payment_key"],
        )
        assert payment == self.state["payment"]
        checkpoint = self.state["webhook_checkpoint"]
        body = checkpoint["body"].encode()
        timestamp = str(int(time.time()))
        signature = hmac.new(
            self.secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
        ).hexdigest()
        result = self.client.post(
            "/v1/webhooks/provider",
            content=body,
            headers={"X-Timestamp": timestamp, "X-Signature": signature},
        )
        assert result.status_code == 200 and result.json()["status"] == "duplicate"
        assert (
            self.call("GET", "/v1/orders/" + checkpoint["order_id"])["status"]
            == "refunded"
        )
        assert (
            self.call("GET", "/v1/refunds/" + checkpoint["refund_id"])["payment_id"]
            == checkpoint["payment_id"]
        )

    def isolation(self):
        self.call(
            "GET", "/v1/orders/" + self.state["order"]["id"], who="beta", expected=404
        )
        response = self.client.get("/v1/orders/" + self.state["order"]["id"])
        assert response.status_code == 401

    def concurrent_payment(self):
        order = self.new_order()
        key = str(uuid4())

        def attempt(_):
            return self.call(
                "POST",
                "/v1/orders/" + order["id"] + "/payments",
                {"simulation": "approved"},
                key=key,
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            values = list(pool.map(attempt, range(4)))
        assert len({v["id"] for v in values}) == 1
        self.call(
            "POST",
            "/v1/orders/" + order["id"] + "/payments",
            {"simulation": "declined"},
            key=key,
            expected=409,
        )

    def new_order(self):
        return self.call(
            "POST",
            "/v1/orders",
            dict(
                customer_id=self.state["customer"]["id"],
                product_id=self.state["product"]["id"],
                quantity=2,
            ),
        )

    def provider_failures(self):
        for mode in ["unavailable", "timeout"]:
            order = self.new_order()
            key = str(uuid4())
            self.call(
                "POST",
                "/v1/orders/" + order["id"] + "/payments",
                {"simulation": mode},
                key=key,
                expected=503,
            )
            assert self.call("GET", "/v1/orders/" + order["id"])["status"] == "created"
            self.call(
                "POST",
                "/v1/orders/" + order["id"] + "/payments",
                {"simulation": "approved"},
                key=key,
            )
        order = self.new_order()
        payment = self.call(
            "POST",
            "/v1/orders/" + order["id"] + "/payments",
            {"simulation": "declined"},
        )
        assert payment["status"] == "declined"
        assert self.call("GET", "/v1/orders/" + order["id"])["status"] == "created"

    def webhook_and_refund(self):
        order = self.new_order()
        payment = self.call(
            "POST", "/v1/orders/" + order["id"] + "/payments", {"simulation": "pending"}
        )
        body = json.dumps(
            dict(
                event_id=str(uuid4()),
                payment_id=payment["id"],
                amount_cents=5000,
                type="payment.confirmed",
            )
        ).encode()
        timestamp = str(int(time.time()))
        signature = hmac.new(
            self.secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
        ).hexdigest()
        headers = {
            "X-Timestamp": timestamp,
            "X-Signature": signature,
            "Content-Type": "application/json",
        }
        assert (
            self.client.post(
                "/v1/webhooks/provider",
                content=body,
                headers=dict(headers, **{"X-Signature": "bad"}),
            ).status_code
            == 401
        )
        first = self.client.post("/v1/webhooks/provider", content=body, headers=headers)
        assert first.status_code == 200 and first.json()["status"] == "accepted"
        assert (
            self.client.post(
                "/v1/webhooks/provider", content=body, headers=headers
            ).json()["status"]
            == "duplicate"
        )
        key = str(uuid4())
        path = "/v1/payments/" + payment["id"] + "/refunds"
        refund = self.call("POST", path, key=key)
        assert self.call("POST", path, key=key) == refund
        self.call("POST", path, expected=409)
        assert self.call("GET", "/v1/orders/" + order["id"])["status"] == "refunded"
        if "webhook_checkpoint" not in self.state:
            self.state["webhook_checkpoint"] = dict(
                body=body.decode(),
                order_id=order["id"],
                refund_id=refund["id"],
                payment_id=payment["id"],
            )

    def database_integrity(self):
        if not self.database:
            raise RuntimeError("SQL integrity requires a database connection")
        with self.database.transaction() as conn:
            # Declarative constraints remain enabled, validated, and backed by valid indexes.
            assert not conn.execute(
                "SELECT 1 FROM pg_constraint WHERE connamespace='public'::regnamespace AND NOT convalidated"
            ).fetchone()
            assert not conn.execute(
                "SELECT 1 FROM pg_index JOIN pg_class ON indexrelid=oid WHERE relnamespace='public'::regnamespace AND NOT indisvalid"
            ).fetchone()
            bad = conn.execute(
                "SELECT 1 FROM orders o WHERE o.total_cents<=0 OR "
                "(o.status='paid' AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.order_id=o.id AND p.status='approved')) OR "
                "(o.status='refunded' AND NOT EXISTS (SELECT 1 FROM payments p JOIN refunds r ON r.payment_id=p.id WHERE p.order_id=o.id AND p.status='refunded')) LIMIT 1"
            ).fetchone()
            assert not bad
            self.database_observation = dict(
                version=conn.execute("SHOW server_version").fetchone()[
                    "server_version"
                ],
                migrations=conn.execute(
                    "SELECT * FROM schema_migrations ORDER BY name"
                ).fetchall(),
                counts={
                    table: conn.execute(
                        "SELECT count(*) AS n FROM " + table
                    ).fetchone()["n"]
                    for table in (
                        "customers",
                        "products",
                        "orders",
                        "payments",
                        "refunds",
                        "webhook_events",
                    )
                },
            )

    def run(self, mode):
        self.check(
            "API e PostgreSQL disponíveis", lambda: self.call("GET", "/health/ready")
        )
        if mode == "baseline":
            self.check("Criação dos dados de referência", self.create_baseline)
        else:
            self.check(
                "Dados de referência e idempotência preservados", self.verify_baseline
            )
        if "order" in self.state:
            self.check("Autenticação e isolamento entre clientes", self.isolation)
            self.check(
                "Pagamentos concorrentes e conflito de idempotência",
                self.concurrent_payment,
            )
            self.check(
                "Recusa, indisponibilidade, timeout e nova tentativa",
                self.provider_failures,
            )
            self.check(
                "Webhook autenticado, entrega duplicada e estorno",
                self.webhook_and_refund,
            )
        if self.database:
            self.check(
                "Constraints SQL, índices e invariantes de negócio",
                self.database_integrity,
            )
        else:
            self.checks.append(
                dict(
                    name="Constraints SQL, índices e invariantes de negócio",
                    status="inconclusive",
                    reason="Conexão SQL não configurada",
                )
            )
        values = sorted(self.latencies)
        return dict(
            schema_version=1,
            generated_at=datetime.now(timezone.utc).isoformat(),
            boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            database=self.database_observation,
            environment=dict(
                os=platform.freedesktop_os_release().get("PRETTY_NAME", "unknown"),
                python=platform.python_version(),
                contract="v1",
            ),
            mode=mode,
            simulation=True,
            status=(
                "passed"
                if all(c["status"] == "passed" for c in self.checks)
                else "failed"
            ),
            checks=self.checks,
            latency_ms=dict(
                samples=len(values),
                median=statistics.median(values) if values else None,
                p95=(
                    values[min(len(values) - 1, int(len(values) * 0.95))]
                    if values
                    else None
                ),
            ),
            latency_scope="Functional requests, includes expected timeout/error scenarios; not a load benchmark",
        )


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(
        temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600
    )
    with os.fdopen(fd, "w") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def reports(output, report):
    save(output / "report.json", report)
    labels = {"passed": "Aprovado", "failed": "Falhou", "inconclusive": "Inconclusivo"}
    rows = "".join(
        "<tr><td>"
        + html.escape(c["name"])
        + "</td><td>"
        + html.escape(labels[c["status"]])
        + "</td><td>"
        + html.escape(c.get("reason", c.get("error", "")))
        + "</td></tr>"
        for c in report["checks"]
    )
    page = (
        '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Guardian — testes de API</title><style>body{font:16px system-ui;max-width:1050px;margin:40px auto;padding:16px}td,th{padding:12px;border:1px solid #aaa;text-align:left}table{border-collapse:collapse}pre{white-space:pre-wrap}</style><h1>Testes da API de referência</h1><p>Dados e pagamentos simulados. Resultado: <strong>'
        + html.escape(labels[report["status"]])
        + "</strong>.</p><p>Falha ou resultado inconclusivo impede a aprovação desta rodada.</p><table><tr><th>Cenário</th><th>Resultado</th><th>Detalhe</th></tr>"
        + rows
        + "</table><p>Latências das verificações funcionais; incluem falhas e atrasos intencionais. Não representam teste de carga.</p><pre>"
        + html.escape(json.dumps(report["latency_ms"], indent=2))
        + "</pre><h2>Ambiente observado</h2><pre>"
        + html.escape(json.dumps(report["environment"], indent=2, ensure_ascii=False))
        + "</pre></html>"
    )
    (output / "report.html").write_text(page)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["baseline", "verify"])
    parser.add_argument("--url", default="http://127.0.0.1:18765")
    parser.add_argument("--credentials", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.mode == "baseline" and args.state.exists():
        parser.error("Baseline state already exists; use verify or a new state path")
    state = {} if args.mode == "baseline" else json.loads(args.state.read_text())
    database = (
        Database(os.environ["SG_DEMO_DATABASE_URL"])
        if os.environ.get("SG_DEMO_DATABASE_URL")
        else None
    )
    runner = Acceptance(
        args.url,
        json.loads(args.credentials.read_text()),
        os.environ["SG_DEMO_WEBHOOK_SECRET"],
        state,
        database,
    )
    try:
        report = runner.run(args.mode)
    finally:
        runner.client.close()
    if args.mode == "baseline" and "order" in state:
        save(args.state, state)
    reports(args.output, report)
    print(json.dumps(dict(status=report["status"], checks=len(report["checks"]))))
    raise SystemExit(0 if report["status"] == "passed" else 1)


if __name__ == "__main__":
    main()
