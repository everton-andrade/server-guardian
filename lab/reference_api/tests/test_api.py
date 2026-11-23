"""Real PostgreSQL integration tests; never substitute SQLite for transactions."""

import hashlib
import hmac
import json
import os
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
pytest.importorskip("fastapi")
httpx = pytest.importorskip("httpx")
from fastapi.testclient import TestClient
from lab.reference_api.admin import bootstrap
from lab.reference_api.app import create_app
from lab.reference_api.db import Database

SECRET = "only-a-test-secret-" + "x" * 32


@pytest.fixture(scope="session")
def database():
    dsn = os.environ.get("SG_REFERENCE_TEST_DSN")
    if not dsn:
        pytest.skip(
            "Set SG_REFERENCE_TEST_DSN to a disposable PostgreSQL *_test database"
        )
    db = Database(dsn)
    with db.transaction() as conn:
        name = conn.execute("SELECT current_database() AS name").fetchone()["name"]
        if not name.endswith("_test"):
            pytest.fail("Refusing destructive tests outside a *_test database")
    db.migrate()
    return db


@pytest.fixture(scope="session")
def provider():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    # Pass the reserved socket to avoid a free-port race.
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "lab.reference_api.provider:app",
            "--fd",
            str(sock.fileno()),
            "--no-access-log",
        ],
        pass_fds=(sock.fileno(),),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                if httpx.get(url + "/health/live", timeout=1).status_code == 200:
                    yield url
                    return
            except httpx.HTTPError:
                time.sleep(0.05)
        raise RuntimeError("Provider did not start")
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        sock.close()


@pytest.fixture
def system(database, provider, tmp_path):
    with database.transaction() as conn:
        conn.execute("TRUNCATE tenants CASCADE")
    credentials = bootstrap(database, tmp_path / "credentials.json")
    app = create_app(database, provider, SECRET)
    with TestClient(app) as client:
        yield client, credentials, database


def request(system, method, path, body=None, key=None, who="alpha"):
    client, credentials, _ = system
    headers = {"Authorization": "Bearer " + credentials[who]["token"]}
    if method == "POST":
        headers["Idempotency-Key"] = key or str(uuid4())
    return client.request(method, path, json=body, headers=headers)


def order(system):
    c = request(system, "POST", "/v1/customers", {"name": "Synthetic customer"})
    p = request(
        system, "POST", "/v1/products", {"name": "Service", "price_cents": 2500}
    )
    r = request(
        system,
        "POST",
        "/v1/orders",
        {"customer_id": c.json()["id"], "product_id": p.json()["id"], "quantity": 2},
    )
    assert r.status_code == 200, r.text
    assert r.json()["total_cents"] == 5000
    return r.json()


def pay(system, item, mode="approved", key=None):
    return request(
        system,
        "POST",
        "/v1/orders/" + item["id"] + "/payments",
        {"simulation": mode},
        key=key,
    )


def webhook(system, payment, event=None, timestamp=None, amount=5000, secret=SECRET):
    body = json.dumps(
        dict(
            event_id=event or str(uuid4()),
            payment_id=payment["id"],
            amount_cents=amount,
            type="payment.confirmed",
        )
    ).encode()
    timestamp = str(timestamp or int(time.time()))
    signature = hmac.new(
        secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
    ).hexdigest()
    return system[0].post(
        "/v1/webhooks/provider",
        content=body,
        headers={
            "X-Timestamp": timestamp,
            "X-Signature": signature,
            "Content-Type": "application/json",
        },
    )


def test_complete_flow_and_refund(system):
    item = order(system)
    payment = pay(system, item).json()
    assert payment["status"] == "approved"
    assert request(system, "GET", "/v1/orders/" + item["id"]).json()["status"] == "paid"
    path = "/v1/payments/" + payment["id"] + "/refunds"
    result = request(system, "POST", path, key="refund")
    assert result.status_code == 200
    assert request(system, "POST", path, key="refund").json() == result.json()
    assert request(system, "POST", path).status_code == 409
    assert (
        request(system, "GET", "/v1/orders/" + item["id"]).json()["status"]
        == "refunded"
    )
    assert pay(system, item).status_code == 409


@pytest.mark.parametrize(
    "mode,expected",
    [("approved", "paid"), ("declined", "created"), ("pending", "created")],
)
def test_payment_outcomes(system, mode, expected):
    item = order(system)
    assert pay(system, item, mode).json()["status"] == mode
    assert (
        request(system, "GET", "/v1/orders/" + item["id"]).json()["status"] == expected
    )


@pytest.mark.parametrize("mode", ["unavailable", "timeout"])
def test_provider_failures_roll_back_and_same_key_retries(system, mode):
    item = order(system)
    assert pay(system, item, mode, key="failed").status_code == 503
    with system[2].transaction() as conn:
        assert conn.execute("SELECT count(*) AS n FROM payments").fetchone()["n"] == 0
        assert (
            conn.execute(
                "SELECT count(*) AS n FROM idempotency WHERE key='failed'"
            ).fetchone()["n"]
            == 0
        )
    # Provider failed: no successful request was committed under this key.
    assert pay(system, item, "approved", key="failed").status_code == 200


def test_idempotency_conflict_and_concurrency(system):
    item = order(system)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: pay(system, item, key="parallel"), range(8)))
    assert all(r.status_code == 200 for r in results)
    assert len({r.json()["id"] for r in results}) == 1
    assert pay(system, item, "declined", key="parallel").status_code == 409
    assert pay(system, item, key="other-key").status_code == 409
    with system[2].transaction() as conn:
        assert conn.execute("SELECT count(*) AS n FROM payments").fetchone()["n"] == 1


def test_concurrent_distinct_payment_keys(system):
    item = order(system)
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(
            pool.map(lambda n: pay(system, item, key="key-" + str(n)), range(6))
        )
    assert sorted(r.status_code for r in results) == [200, 409, 409, 409, 409, 409]


def test_tenant_isolation(system):
    item = order(system)
    assert (
        request(system, "GET", "/v1/orders/" + item["id"], who="beta").status_code
        == 404
    )
    assert (
        request(
            system, "POST", "/v1/orders/" + item["id"] + "/payments", {}, who="beta"
        ).status_code
        == 404
    )
    assert (
        request(
            system,
            "POST",
            "/v1/orders",
            dict(
                customer_id=item["customer_id"],
                product_id=item["product_id"],
                quantity=1,
            ),
            who="beta",
        ).status_code
        == 404
    )


def test_authentication_and_validation(system):
    assert system[0].get("/v1/orders/" + str(uuid4())).status_code == 401
    assert (
        system[0]
        .get("/v1/orders/" + str(uuid4()), headers={"Authorization": "Bearer invalid"})
        .status_code
        == 401
    )
    for value in [0, -1, True, 1.5, "100"]:
        assert (
            request(
                system, "POST", "/v1/products", {"name": "x", "price_cents": value}
            ).status_code
            == 422
        )
    assert (
        request(system, "POST", "/v1/customers", {"name": "x", "extra": 1}).status_code
        == 422
    )
    assert request(system, "GET", "/v1/orders/not-a-uuid").status_code == 422
    assert (
        system[0]
        .post(
            "/v1/customers",
            json={"name": "x"},
            headers={"Authorization": "Bearer " + system[1]["alpha"]["token"]},
        )
        .status_code
        == 422
    )


@pytest.mark.parametrize("name", ["bad\x00name", "bad\ud800name", "bad\udfffname"])
def test_unstorable_name_is_validation_error_without_writing(system, name):
    client, credentials, database = system
    with database.transaction() as conn:
        before = conn.execute("SELECT count(*) AS n FROM customers").fetchone()["n"]
    response = client.post(
        "/v1/customers",
        content=json.dumps({"name": name}).encode("ascii"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + credentials["alpha"]["token"],
            "Idempotency-Key": str(uuid4()),
        },
    )
    assert response.status_code == 422
    assert all("input" not in error for error in response.json()["detail"])
    with database.transaction() as conn:
        assert conn.execute("SELECT count(*) AS n FROM customers").fetchone()["n"] == before


def test_webhook_signature_replay_and_amount(system):
    item = order(system)
    payment = pay(system, item, "pending").json()
    assert webhook(system, payment, secret="wrong").status_code == 401
    assert webhook(system, payment, timestamp=int(time.time()) - 301).status_code == 401
    assert webhook(system, payment, amount=1).status_code == 409
    event = str(uuid4())
    assert webhook(system, payment, event=event).json()["status"] == "accepted"
    assert webhook(system, payment, event=event).json()["status"] == "duplicate"
    assert webhook(system, payment, event=event, amount=1).status_code == 409
    assert request(system, "GET", "/v1/orders/" + item["id"]).json()["status"] == "paid"
    with system[2].transaction() as conn:
        assert (
            conn.execute("SELECT count(*) AS n FROM webhook_events").fetchone()["n"]
            == 1
        )


def test_refund_cannot_be_reversed_by_webhook(system):
    item = order(system)
    payment = pay(system, item).json()
    assert (
        request(
            system, "POST", "/v1/payments/" + payment["id"] + "/refunds"
        ).status_code
        == 200
    )
    assert webhook(system, payment).status_code == 409
    assert (
        request(system, "GET", "/v1/orders/" + item["id"]).json()["status"]
        == "refunded"
    )


def test_concurrent_webhook_deduplication(system):
    payment = pay(system, order(system), "pending").json()
    event = str(uuid4())
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(
            pool.map(lambda _: webhook(system, payment, event=event), range(6))
        )
    assert all(r.status_code == 200 for r in results)
    assert sum(r.json()["status"] == "accepted" for r in results) == 1


def test_migrations_and_bootstrap_are_repeatable(system, tmp_path):
    db = system[2]
    db.migrate()
    p = tmp_path / "credentials.json"
    credentials = bootstrap(db, p)
    assert bootstrap(db, p) == credentials
    p.chmod(0o644)
    with pytest.raises(RuntimeError):
        bootstrap(db, p)


def test_database_failure_does_not_leak_secrets(system):
    broken = Database("postgresql://hidden-user:do-not-leak@127.0.0.1:1/missing")
    with TestClient(create_app(broken, "http://127.0.0.1:1", SECRET)) as client:
        assert client.get("/health/live").status_code == 200
        r = client.get("/health/ready")
        assert r.status_code == 503
        assert "do-not-leak" not in r.text and "hidden-user" not in r.text


def test_openapi_contract_snapshot(system):
    expected = json.loads((Path(__file__).parents[1] / "openapi.json").read_text())
    assert system[0].get("/openapi.json").json() == expected


def test_unknown_or_modified_migration_is_rejected(system):
    db = system[2]
    with db.transaction() as conn:
        conn.execute("UPDATE schema_migrations SET sha256='modified'")
    try:
        with pytest.raises(RuntimeError):
            db.migrate()
    finally:
        p = Path(__file__).parents[1] / "migrations/001_initial.sql"
        with db.transaction() as conn:
            conn.execute(
                "UPDATE schema_migrations SET sha256=%s",
                (hashlib.sha256(p.read_bytes()).hexdigest(),),
            )


def test_acceptance_preserves_baseline_and_reports_without_secrets(system, tmp_path):
    from lab.reference_api.acceptance import Acceptance, reports

    runner = Acceptance("http://unused", system[1], SECRET, {}, system[2])
    runner.client.close()
    runner.client = system[0]
    baseline = runner.run("baseline")
    assert baseline["status"] == "passed"
    preserved = json.dumps(runner.state, sort_keys=True)
    runner.checks = []
    runner.latencies = []
    after = runner.run("verify")
    assert after["status"] == "passed"
    assert json.dumps(runner.state, sort_keys=True) == preserved
    reports(tmp_path, after)
    text = (tmp_path / "report.json").read_text() + (
        tmp_path / "report.html"
    ).read_text()
    assert SECRET not in text
    assert all(c["token"] not in text for c in system[1].values())
    # A 200 response is insufficient when persisted business data changed.
    with system[2].transaction() as conn:
        conn.execute(
            "UPDATE orders SET total_cents=1 WHERE id=%s",
            (runner.state["order"]["id"],),
        )
    assert not runner.check("Detect data drift", runner.verify_baseline)


def test_acceptance_missing_sql_is_inconclusive(system):
    from lab.reference_api.acceptance import Acceptance

    runner = Acceptance("http://unused", system[1], SECRET, {})
    runner.client.close()
    runner.client = system[0]
    report = runner.run("baseline")
    assert report["status"] == "failed"
    assert any(c["status"] == "inconclusive" for c in report["checks"])
