"""Versioned request contracts; amounts are integer cents, never floats."""

from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator

UUID_PATTERN = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Customer(Input):
    name: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00]+$")

    @field_validator("name")
    @classmethod
    def database_text(cls, value):
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            raise ValueError("Name must contain valid Unicode scalar values") from None
        return value


class Product(Customer):
    price_cents: int = Field(gt=0, le=100_000_000)


class Order(Input):
    # UUID strings remain compatible with JSON and strict validation.
    customer_id: str = Field(pattern=UUID_PATTERN)
    product_id: str = Field(pattern=UUID_PATTERN)
    quantity: int = Field(ge=1, le=100)


class Payment(Input):
    simulation: Literal["approved", "declined", "pending", "unavailable", "timeout"] = (
        "approved"
    )


class Webhook(Input):
    event_id: str = Field(pattern=UUID_PATTERN)
    payment_id: str = Field(pattern=UUID_PATTERN)
    amount_cents: int = Field(gt=0)
    type: Literal["payment.confirmed"]


class Resource(BaseModel):
    id: UUID
    tenant_id: UUID


class CustomerOut(Resource):
    name: str


class ProductOut(CustomerOut):
    price_cents: int


class OrderOut(Resource):
    customer_id: UUID
    product_id: UUID
    quantity: int
    total_cents: int
    status: Literal["created", "paid", "refunded"]


class PaymentOut(Resource):
    order_id: UUID
    provider_id: str
    amount_cents: int
    status: Literal["approved", "declined", "pending", "refunded"]


class RefundOut(Resource):
    payment_id: UUID


class ErrorResponse(BaseModel):
    """Preserve existing string domain errors and structured validation errors."""

    detail: str | list[dict]
