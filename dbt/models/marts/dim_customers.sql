WITH stg_cust AS (
    SELECT * FROM {{ ref('stg_customers') }}
),
order_stats AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id) AS lifetime_orders,
        ROUND(SUM(revenue), 2) AS lifetime_revenue,
        MIN(order_date) AS first_order_date,
        MAX(order_date) AS last_order_date
    FROM {{ ref('int_sales_enriched') }}
    GROUP BY customer_id
)

SELECT
    c.customer_id,
    c.customer_name,
    c.email,
    c.segment,
    c.region,
    c.signup_date,
    COALESCE(s.lifetime_orders, 0) AS lifetime_orders,
    COALESCE(s.lifetime_revenue, 0.00) AS lifetime_revenue,
    s.first_order_date,
    s.last_order_date
FROM stg_cust c
LEFT JOIN order_stats s
    ON c.customer_id = s.customer_id
