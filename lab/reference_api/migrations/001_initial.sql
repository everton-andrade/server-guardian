CREATE TABLE tenants (
    id uuid PRIMARY KEY,
    name text NOT NULL,
    key_hash text NOT NULL UNIQUE
);
CREATE TABLE customers (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL REFERENCES tenants,
    name text NOT NULL,
    UNIQUE (tenant_id, id)
);
CREATE TABLE products (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL REFERENCES tenants,
    name text NOT NULL,
    price_cents integer NOT NULL CHECK (price_cents > 0),
    UNIQUE (tenant_id, id)
);
CREATE TABLE orders (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL REFERENCES tenants,
    customer_id uuid NOT NULL,
    product_id uuid NOT NULL,
    quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 100),
    total_cents bigint NOT NULL CHECK (total_cents > 0),
    status text NOT NULL DEFAULT 'created' CHECK (status IN ('created','paid','refunded')),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, customer_id) REFERENCES customers(tenant_id,id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES products(tenant_id,id)
);
CREATE TABLE payments (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    order_id uuid NOT NULL,
    provider_id text NOT NULL UNIQUE,
    amount_cents bigint NOT NULL CHECK (amount_cents > 0),
    status text NOT NULL CHECK (status IN ('approved','declined','pending','refunded')),
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, order_id) REFERENCES orders(tenant_id,id)
);
CREATE UNIQUE INDEX one_active_payment ON payments(order_id)
    WHERE status IN ('approved','pending','refunded');
CREATE TABLE refunds (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    payment_id uuid NOT NULL UNIQUE,
    FOREIGN KEY (tenant_id, payment_id) REFERENCES payments(tenant_id,id)
);
CREATE TABLE idempotency (
    tenant_id uuid NOT NULL REFERENCES tenants,
    key text NOT NULL,
    request_hash text NOT NULL,
    response jsonb NOT NULL,
    PRIMARY KEY (tenant_id,key)
);
CREATE TABLE webhook_events (
    id uuid PRIMARY KEY,
    request_hash text NOT NULL,
    payment_id uuid NOT NULL REFERENCES payments
);
