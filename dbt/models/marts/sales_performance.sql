SELECT
    d.year_month,
    p.category,
    f.region,
    f.sales_channel,
    COUNT(DISTINCT f.order_id) AS total_orders,
    SUM(f.quantity) AS total_units_sold,
    ROUND(SUM(f.revenue), 2) AS total_revenue,
    ROUND(SUM(f.total_cost), 2) AS total_cost,
    ROUND(SUM(f.profit), 2) AS total_profit,
    ROUND(CASE WHEN SUM(f.revenue) > 0 THEN (SUM(f.profit) / SUM(f.revenue)) * 100.0 ELSE 0 END, 2) AS profit_margin_pct
FROM {{ ref('fct_sales') }} f
LEFT JOIN {{ ref('dim_dates') }} d ON f.date_key = d.date_key
LEFT JOIN {{ ref('dim_products') }} p ON f.product_id = p.product_id
GROUP BY 1, 2, 3, 4
