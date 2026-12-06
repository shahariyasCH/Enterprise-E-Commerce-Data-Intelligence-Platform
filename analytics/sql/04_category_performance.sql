-- 04. Category Performance Breakdown
SELECT
    category,
    COUNT(DISTINCT order_id) AS total_orders,
    SUM(quantity) AS units_sold,
    ROUND(SUM(revenue), 2) AS total_revenue,
    ROUND(SUM(total_cost), 2) AS total_cost,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(CASE WHEN SUM(revenue) > 0 THEN (SUM(profit) / SUM(revenue)) * 100.0 ELSE 0 END, 2) AS profit_margin_pct,
    ROUND(SUM(revenue) * 100.0 / NULLIF((SELECT SUM(revenue) FROM sales_transactions), 0), 2) AS revenue_share_pct
FROM sales_transactions
GROUP BY category
ORDER BY total_revenue DESC;
