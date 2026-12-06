-- 10. Sales Channel Performance and Revenue Contribution
SELECT
    sales_channel,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(DISTINCT customer_id) AS unique_customers,
    SUM(quantity) AS units_sold,
    ROUND(SUM(revenue), 2) AS total_revenue,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(AVG(revenue), 2) AS avg_order_value,
    ROUND(SUM(revenue) * 100.0 / NULLIF((SELECT SUM(revenue) FROM sales_transactions), 0), 2) AS revenue_contribution_pct
FROM sales_transactions
GROUP BY sales_channel
ORDER BY total_revenue DESC;
