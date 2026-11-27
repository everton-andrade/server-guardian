"""Loopback-only synthetic business API. Never processes real payments."""

import hashlib
import hmac
import os
import time
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from .db import Database
from .models import (
    Customer,
    Order,
    Payment,
    Product,
    Webhook,
    CustomerOut,
    ProductOut,
    OrderOut,
    PaymentOut,
    RefundOut,
    ErrorResponse,
)

KEY_HEADER = Header(
    alias="Idempotency-Key",
    json_schema_extra={"minLength": 1, "maxLength": 100, "pattern": r"^[\x20-\x7e]+$"},
)
from .service import Service, identifier


def create_app(database=None, provider_url=None, webhook_secret=None):
    database = database or Database(os.environ["SG_DEMO_DATABASE_URL"])
    provider_url = provider_url or os.environ.get(
        "SG_DEMO_PROVIDER_URL", "http://127.0.0.1:18766"
    )
    webhook_secret = webhook_secret or os.environ["SG_DEMO_WEBHOOK_SECRET"]
    if len(webhook_secret) < 32:
        raise ValueError("Webhook secret must have at least 32 characters")
    app = FastAPI(
        title="Server Guardian — API de referência (simulação)",
        version="1.0.0",
        description="Dados artificiais. Nenhuma operação financeira real. Contrato /v1.",
        responses={
            code: {"model": ErrorResponse, "description": description}
            for code, description in {
                400: "Malformed body or invalid idempotency key",
                401: "Missing, invalid or expired authentication",
                404: "Resource not found in the authenticated tenant",
                409: "Idempotency or business-state conflict",
                413: "Webhook body exceeds the allowed size",
                422: "Request validation or domain validation failed",
                503: "Database or provider temporarily unavailable",
            }.items()
        },
    )
    service = Service(database, provider_url)
    bearer = HTTPBearer(auto_error=False)

    @app.middleware("http")
    async def response_security_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        if response.headers.get("content-type", "").startswith("application/json"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Invalid Unicode and submitted secrets must not be echoed by the encoder.
        errors = [{k: v for k, v in e.items() if k != "input"} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": jsonable_encoder(errors)})

    @app.exception_handler(psycopg.Error)
    async def database_error(request, exc):
        return JSONResponse(
            status_code=503, content={"detail": "Database temporarily unavailable"}
        )

    def tenant(auth: HTTPAuthorizationCredentials = Depends(bearer)):
        if not auth or len(auth.credentials) > 200:
            raise HTTPException(
                401,
                "Valid bearer token required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        hashed = hashlib.sha256(auth.credentials.encode()).hexdigest()
        with database.transaction() as conn:
            row = conn.execute(
                "SELECT id FROM tenants WHERE key_hash=%s", (hashed,)
            ).fetchone()
        if not row:
            raise HTTPException(
                401,
                "Valid bearer token required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return row["id"]

    @app.get("/health/live", tags=["health"])
    def live():
        return dict(status="ok", simulation=True, contract="v1")

    @app.get("/health/ready", tags=["health"])
    def ready():
        with database.transaction() as conn:
            conn.execute("SELECT 1 FROM schema_migrations LIMIT 1").fetchone()
        return dict(status="ready")

    @app.post("/v1/customers", response_model=CustomerOut, tags=["customers"])
    def customer(
        data: Customer,
        tenant_id: UUID = Depends(tenant),
        key: str = KEY_HEADER,
    ):
        return service.mutate(
            tenant_id,
            key,
            "customer",
            data.model_dump(),
            lambda c: service.create(c, "customers", tenant_id, data.model_dump()),
        )

    @app.post("/v1/products", response_model=ProductOut, tags=["products"])
    def product(
        data: Product,
        tenant_id: UUID = Depends(tenant),
        key: str = KEY_HEADER,
    ):
        return service.mutate(
            tenant_id,
            key,
            "product",
            data.model_dump(),
            lambda c: service.create(c, "products", tenant_id, data.model_dump()),
        )

    @app.post("/v1/orders", response_model=OrderOut, tags=["orders"])
    def order(
        data: Order,
        tenant_id: UUID = Depends(tenant),
        key: str = KEY_HEADER,
    ):
        payload = data.model_dump()
        identifier(data.customer_id)
        identifier(data.product_id)
        return service.mutate(
            tenant_id,
            key,
            "order",
            payload,
            lambda c: service.order(c, tenant_id, payload),
        )

    @app.post(
        "/v1/orders/{order_id}/payments", response_model=PaymentOut, tags=["payments"]
    )
    def pay(
        order_id: UUID,
        data: Payment,
        tenant_id: UUID = Depends(tenant),
        key: str = KEY_HEADER,
    ):
        payload = data.model_dump()
        return service.mutate(
            tenant_id,
            key,
            "pay:" + str(order_id),
            payload,
            lambda c: service.pay(c, tenant_id, order_id, payload, key),
        )

    @app.post(
        "/v1/payments/{payment_id}/refunds", response_model=RefundOut, tags=["payments"]
    )
    def refund(
        payment_id: UUID,
        tenant_id: UUID = Depends(tenant),
        key: str = KEY_HEADER,
    ):
        return service.mutate(
            tenant_id,
            key,
            "refund:" + str(payment_id),
            {},
            lambda c: service.refund(c, tenant_id, payment_id),
        )

    def reader(table):
        def get(item_id: UUID, tenant_id: UUID = Depends(tenant)):
            with database.transaction() as conn:
                return service.get(conn, table, tenant_id, item_id)

        get.__name__ = "get_" + table
        return get

    for table, model in [
        ("customers", CustomerOut),
        ("products", ProductOut),
        ("orders", OrderOut),
        ("payments", PaymentOut),
        ("refunds", RefundOut),
    ]:
        app.get("/v1/" + table + "/{item_id}", response_model=model, tags=[table])(
            reader(table)
        )

    @app.post("/v1/webhooks/provider", tags=["webhooks"])
    async def webhook(
        request: Request,
        timestamp: str = Header(default="", alias="X-Timestamp"),
        signature: str = Header(default="", alias="X-Signature"),
    ):
        if len(timestamp) > 20:
            raise HTTPException(401, "Invalid webhook authentication")
        try:
            fresh = abs(time.time() - int(timestamp)) <= 300
        except ValueError:
            fresh = False
        if not fresh:
            raise HTTPException(401, "Invalid or expired webhook authentication")
        body = b""
        async for chunk in request.stream():
            body += chunk
            if len(body) > 8192:
                raise HTTPException(413, "Webhook too large")
        expected = hmac.new(
            webhook_secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise HTTPException(401, "Invalid webhook authentication")
        try:
            data = Webhook.model_validate_json(body).model_dump()
        except ValidationError:
            raise HTTPException(422, "Invalid webhook payload") from None
        return await run_in_threadpool(service.webhook, data)

    return app
