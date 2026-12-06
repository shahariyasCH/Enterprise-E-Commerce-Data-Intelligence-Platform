-- 12. Payment Status Analysis and Revenue Realization
SELECT
    payment_status,
    COUNT(DISTINCT order_id) AS order_count,
    ROUND(COUNT(DISTINCT order_id) * 100.0 / NULLIF((SELECT COUNT(DISTINCT order_id) FROM sales_transactions), 0), 2) AS order_share_pct,
    ROUND(SUM(revenue), 2) AS total_revenue,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(AVG(revenue), 2) AS avg_order_value
FROM sales_transactions
GROUP BY payment_status
ORDER BY order_count DESC;
