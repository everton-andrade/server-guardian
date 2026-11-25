"""Regressions reproduced by dynamic scanning, independent of PostgreSQL availability."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("psycopg")
from fastapi.testclient import TestClient
from lab.reference_api.app import create_app
from lab.reference_api.models import Customer, Product, Order
from pydantic import ValidationError


@pytest.mark.parametrize("name", ["a\x00b", "a\ud800b", "a\udfffb"])
def test_names_rejected_before_database_write(name):
    for model, extra in [(Customer, {}), (Product, {"price_cents": 10})]:
        with pytest.raises(ValidationError):
            model(name=name, **extra)


def test_invalid_utf8_error_does_not_echo_unencodable_input():
    client = TestClient(create_app(database=object(), webhook_secret="x" * 32))
    response = client.get("/v1/customers/invalid-uuid")
    assert response.status_code in (401, 422)
    # Exercise the actual exception handler without authentication/database coupling.
    from fastapi.exceptions import RequestValidationError
    import asyncio
    app = create_app(database=object(), webhook_secret="x" * 32)
    handler = app.exception_handlers[RequestValidationError]
    exc = RequestValidationError([dict(type="string_unicode", loc=("body", "name"), msg="Invalid Unicode", input="\ud800")])
    reply = asyncio.run(handler(None, exc))
    assert reply.status_code == 422
    assert b'"input"' not in reply.body
    assert b'"detail"' in reply.body


def test_schema_describes_domain_errors_and_ascii_idempotency():
    schema = create_app(database=object(), webhook_secret="x" * 32).openapi()
    route = schema["paths"]["/v1/customers"]["post"]
    assert {"400", "401", "409", "422", "503"} <= route["responses"].keys()
    header = next(p for p in route["parameters"] if p["name"] == "Idempotency-Key")
    assert header["schema"]["maxLength"] == 100
    with pytest.raises(ValidationError):
        Order(customer_id="0" * 36, product_id="0" * 36, quantity=1)


def test_json_responses_cannot_be_cached_or_content_sniffed():
    client = TestClient(create_app(database=object(), webhook_secret="x" * 32))
    for path in ("/health/live", "/v1/customers/invalid"):
        response = client.get(path)
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["Cache-Control"] == "no-store"
