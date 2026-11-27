"""Tenant-scoped operations. All mutations share one transaction boundary."""

import hashlib
import json
from uuid import UUID, uuid4

import httpx
from fastapi import HTTPException
from psycopg.types.json import Jsonb


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def identifier(value):
    try:
        return UUID(str(value))
    except ValueError:
        raise HTTPException(422, "Invalid UUID") from None


def document(row):
    return {k: str(v) if isinstance(v, UUID) else v for k, v in row.items()}


class Service:
    tables = frozenset(("customers", "products", "orders", "payments", "refunds"))

    def __init__(self, database, provider_url):
        self.database = database
        self.provider_url = provider_url

    def get(self, conn, table, tenant, item_id, lock=False):
        if table not in self.tables:
            raise ValueError("Unknown resource")
        row = conn.execute(
            f"SELECT * FROM {table} WHERE tenant_id=%s AND id=%s"
            + (" FOR UPDATE" if lock else ""),
            (tenant, identifier(item_id)),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Resource not found")
        return document(row)

    def mutate(self, tenant, key, action, payload, operation):
        if (
            not key
            or not 1 <= len(key) <= 100
            or not key.isascii()
            or not key.isprintable()
        ):
            raise HTTPException(
                400, "Idempotency-Key must contain 1–100 printable ASCII characters"
            )
        request_hash = digest([action, payload])
        # Same tenant/key is serialized even when its row does not exist yet.
        lock = int.from_bytes(
            hashlib.sha256(f"{tenant}:{key}".encode()).digest()[:8], "big", signed=True
        )
        with self.database.transaction() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (lock,))
            saved = conn.execute(
                "SELECT * FROM idempotency WHERE tenant_id=%s AND key=%s", (tenant, key)
            ).fetchone()
            if saved:
                if saved["request_hash"] != request_hash:
                    raise HTTPException(
                        409, "Idempotency key reused for a different request"
                    )
                return saved["response"]
            result = operation(conn)
            conn.execute(
                "INSERT INTO idempotency VALUES (%s,%s,%s,%s)",
                (tenant, key, request_hash, Jsonb(result)),
            )
            return result

    def create(self, conn, table, tenant, values):
        if table not in self.tables:
            raise ValueError("Unknown resource")
        values = dict(id=uuid4(), tenant_id=tenant, **values)
        columns = ",".join(values)
        row = conn.execute(
            f"INSERT INTO {table} ({columns}) VALUES "
            f'({",".join(["%s"] * len(values))}) RETURNING *',
            tuple(values.values()),
        ).fetchone()
        return document(row)

    def order(self, conn, tenant, data):
        self.get(conn, "customers", tenant, data["customer_id"])
        product = self.get(conn, "products", tenant, data["product_id"])
        return self.create(
            conn,
            "orders",
            tenant,
            dict(**data, total_cents=product["price_cents"] * data["quantity"]),
        )

    def pay(self, conn, tenant, order_id, data, key):
        order = self.get(conn, "orders", tenant, order_id, lock=True)
        existing = conn.execute(
            "SELECT id FROM payments WHERE order_id=%s "
            "AND status IN ('approved','pending','refunded')",
            (identifier(order_id),),
        ).fetchone()
        if order["status"] != "created" or existing:
            raise HTTPException(409, "Order already has an active payment")
        try:
            response = httpx.post(
                self.provider_url + "/charge",
                timeout=1,
                json=dict(
                    reference=digest([str(tenant), key]),
                    amount_cents=order["total_cents"],
                    **data,
                ),
            )
            response.raise_for_status()
            remote = response.json()
            if (
                remote["status"] not in ("approved", "declined", "pending")
                or remote["amount_cents"] != order["total_cents"]
                or not isinstance(remote["id"], str)
            ):
                raise ValueError("Invalid provider response")
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            raise HTTPException(
                503, "Simulated provider unavailable; retry with the same key"
            ) from None
        payment = self.create(
            conn,
            "payments",
            tenant,
            dict(
                order_id=order_id,
                provider_id=remote["id"],
                amount_cents=order["total_cents"],
                status=remote["status"],
            ),
        )
        if payment["status"] == "approved":
            conn.execute(
                "UPDATE orders SET status='paid' WHERE id=%s", (identifier(order_id),)
            )
        return payment

    def refund(self, conn, tenant, payment_id):
        payment = self.get(conn, "payments", tenant, payment_id, lock=True)
        if payment["status"] != "approved":
            raise HTTPException(409, "Only approved payments can be refunded once")
        conn.execute(
            "UPDATE payments SET status='refunded' WHERE id=%s",
            (identifier(payment_id),),
        )
        conn.execute(
            "UPDATE orders SET status='refunded' WHERE id=%s",
            (identifier(payment["order_id"]),),
        )
        return self.create(conn, "refunds", tenant, dict(payment_id=payment_id))

    def webhook(self, data):
        event_id, payment_id = identifier(data["event_id"]), identifier(
            data["payment_id"]
        )
        request_hash = digest(data)
        with self.database.transaction() as conn:
            conn.execute(
                "SELECT pg_advisory_xact_lock(%s)",
                (int.from_bytes(event_id.bytes[:8], "big", signed=True),),
            )
            old = conn.execute(
                "SELECT * FROM webhook_events WHERE id=%s", (event_id,)
            ).fetchone()
            if old:
                if old["request_hash"] != request_hash:
                    raise HTTPException(409, "Conflicting webhook event")
                return dict(status="duplicate")
            payment = conn.execute(
                "SELECT * FROM payments WHERE id=%s FOR UPDATE", (payment_id,)
            ).fetchone()
            if payment is None:
                raise HTTPException(404, "Payment not found")
            if payment["amount_cents"] != data["amount_cents"]:
                raise HTTPException(409, "Webhook amount mismatch")
            if payment["status"] not in ("pending", "approved"):
                raise HTTPException(409, "Payment cannot be confirmed")
            conn.execute(
                "UPDATE payments SET status='approved' WHERE id=%s", (payment_id,)
            )
            conn.execute(
                "UPDATE orders SET status='paid' WHERE id=%s", (payment["order_id"],)
            )
            conn.execute(
                "INSERT INTO webhook_events VALUES (%s,%s,%s)",
                (event_id, request_hash, payment_id),
            )
        return dict(status="accepted")
