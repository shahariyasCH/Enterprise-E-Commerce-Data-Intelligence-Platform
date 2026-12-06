WITH orders AS (
    SELECT * FROM {{ ref('stg_orders') }}
),
products AS (
    SELECT * FROM {{ ref('stg_products') }}
)

SELECT
    o.order_id,
    o.order_date,
    DATE_TRUNC('month', o.order_date) AS order_month_date,
    TO_CHAR(o.order_date, 'YYYY-MM') AS year_month,
    o.customer_id,
    o.customer_name,
    o.product_id,
    COALESCE(p.product_name, o.product_name) AS product_name,
    COALESCE(p.category, o.category) AS category,
    o.region,
    o.sales_channel,
    o.payment_status,
    o.shipping_status,
    o.quantity,
    o.unit_price,
    o.unit_cost,
    o.discount,
    ROUND(o.quantity * o.unit_price, 2) AS gross_amount,
    ROUND(o.quantity * o.unit_price - o.discount, 2) AS revenue,
    ROUND(o.quantity * o.unit_cost, 2) AS total_cost,
    ROUND((o.quantity * o.unit_price - o.discount) - (o.quantity * o.unit_cost), 2) AS profit
FROM orders o
LEFT JOIN products p
    ON o.product_id = p.product_id
