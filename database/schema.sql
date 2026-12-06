-- ============================================================================
-- Enterprise E-Commerce Data Intelligence Platform - SQLite Operational &
-- Star-Schema Database DDL
-- ============================================================================

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS customers (
    customer_id   TEXT PRIMARY KEY,
    customer_name TEXT NOT NULL,
    email         TEXT,
    segment       TEXT,
    region        TEXT,
    signup_date   TEXT
);

CREATE TABLE IF NOT EXISTS products (
    product_id   TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    category     TEXT NOT NULL,
    unit_price   REAL NOT NULL CHECK (unit_price >= 0),
    unit_cost    REAL NOT NULL CHECK (unit_cost >= 0)
);

CREATE TABLE IF NOT EXISTS regions (
    region_id   TEXT PRIMARY KEY,
    region      TEXT NOT NULL UNIQUE,
    country     TEXT,
    market_tier TEXT
);

CREATE TABLE IF NOT EXISTS dim_dates (
    date_key     TEXT PRIMARY KEY,
    year         INTEGER NOT NULL,
    quarter      TEXT NOT NULL,
    month        INTEGER NOT NULL,
    month_name   TEXT NOT NULL,
    year_month   TEXT NOT NULL,
    day          INTEGER NOT NULL,
    day_of_week  TEXT NOT NULL,
    is_weekend   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    order_id        TEXT PRIMARY KEY,
    order_date      TEXT NOT NULL,
    customer_id     TEXT NOT NULL,
    region_id       TEXT NOT NULL,
    region          TEXT NOT NULL,
    sales_channel   TEXT NOT NULL,
    payment_status  TEXT NOT NULL CHECK (payment_status IN ('Paid', 'Pending', 'Refunded', 'Failed')),
    shipping_status TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    FOREIGN KEY (region_id)   REFERENCES regions(region_id)
);

CREATE TABLE IF NOT EXISTS order_items (
    order_item_id TEXT PRIMARY KEY,
    order_id      TEXT NOT NULL,
    product_id    TEXT NOT NULL,
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    REAL NOT NULL CHECK (unit_price >= 0),
    unit_cost     REAL NOT NULL CHECK (unit_cost >= 0),
    discount      REAL NOT NULL CHECK (discount >= 0),
    gross_amount  REAL NOT NULL,
    revenue       REAL NOT NULL,
    total_cost    REAL NOT NULL,
    profit        REAL NOT NULL,
    profit_margin REAL NOT NULL,
    FOREIGN KEY (order_id)   REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

CREATE TABLE IF NOT EXISTS sales_transactions (
    order_id        TEXT PRIMARY KEY,
    order_date      TEXT NOT NULL,
    order_year      INTEGER NOT NULL,
    order_month     INTEGER NOT NULL,
    order_quarter   TEXT NOT NULL,
    year_month      TEXT NOT NULL,
    day_of_week     TEXT NOT NULL,
    customer_id     TEXT NOT NULL,
    customer_name   TEXT NOT NULL,
    product_id      TEXT NOT NULL,
    product_name    TEXT NOT NULL,
    category        TEXT NOT NULL,
    region_id       TEXT NOT NULL,
    region          TEXT NOT NULL,
    sales_channel   TEXT NOT NULL,
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    unit_price      REAL NOT NULL CHECK (unit_price >= 0),
    unit_cost       REAL NOT NULL CHECK (unit_cost >= 0),
    discount        REAL NOT NULL CHECK (discount >= 0),
    discount_pct    REAL NOT NULL,
    gross_amount    REAL NOT NULL,
    revenue         REAL NOT NULL,
    total_cost      REAL NOT NULL,
    profit          REAL NOT NULL,
    profit_margin   REAL NOT NULL,
    payment_status  TEXT NOT NULL CHECK (payment_status IN ('Paid', 'Pending', 'Refunded', 'Failed')),
    shipping_status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id            TEXT PRIMARY KEY,
    started_at        TEXT NOT NULL,
    completed_at      TEXT NOT NULL,
    duration_seconds  REAL NOT NULL,
    source_records    INTEGER NOT NULL,
    processed_records INTEGER NOT NULL,
    rejected_records  INTEGER NOT NULL,
    duplicate_records INTEGER NOT NULL,
    quality_score     REAL NOT NULL,
    quality_failures  INTEGER NOT NULL,
    status            TEXT NOT NULL,
    notes             TEXT
);

CREATE TABLE IF NOT EXISTS rejected_records (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id           TEXT NOT NULL,
    order_id         TEXT,
    rejection_reason TEXT NOT NULL,
    raw_payload      TEXT,
    rejected_at      TEXT NOT NULL
);

-- Analytical Star-Schema Views (SQLite local dbt equivalent)
CREATE VIEW IF NOT EXISTS dim_customers AS
SELECT customer_id, customer_name, email, segment, region, signup_date
FROM customers;

CREATE VIEW IF NOT EXISTS dim_products AS
SELECT product_id, product_name, category, unit_price, unit_cost
FROM products;

CREATE VIEW IF NOT EXISTS dim_regions AS
SELECT region_id, region, country, market_tier
FROM regions;

CREATE VIEW IF NOT EXISTS fact_sales AS
SELECT
    oi.order_item_id,
    o.order_id,
    o.order_date AS date_key,
    o.customer_id,
    oi.product_id,
    o.region_id,
    o.sales_channel,
    o.payment_status,
    o.shipping_status,
    oi.quantity,
    oi.unit_price,
    oi.unit_cost,
    oi.discount,
    oi.gross_amount,
    oi.revenue,
    oi.total_cost,
    oi.profit,
    oi.profit_margin
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id;

CREATE INDEX IF NOT EXISTS idx_sales_tx_date ON sales_transactions(order_date);
CREATE INDEX IF NOT EXISTS idx_sales_tx_region ON sales_transactions(region);
CREATE INDEX IF NOT EXISTS idx_sales_tx_category ON sales_transactions(category);
CREATE INDEX IF NOT EXISTS idx_sales_tx_customer ON sales_transactions(customer_id);
