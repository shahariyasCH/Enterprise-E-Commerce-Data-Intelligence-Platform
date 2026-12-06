SELECT
    order_id,
    order_date AS date_key,
    customer_id,
    product_id,
    region,
    sales_channel,
    payment_status,
    shipping_status,
    quantity,
    unit_price,
    unit_cost,
    discount,
    gross_amount,
    revenue,
    total_cost,
    profit,
    CASE
        WHEN revenue > 0 THEN ROUND((profit / revenue) * 100.0, 2)
        ELSE 0.0
    END AS profit_margin
FROM {{ ref('int_sales_enriched') }}
