-- 08. Average Order Value (AOV) by Channel and Region
SELECT
    sales_channel,
    region,
    COUNT(DISTINCT order_id) AS order_count,
    ROUND(SUM(revenue), 2) AS total_revenue,
    ROUND(AVG(revenue), 2) AS average_order_value,
    ROUND(MIN(revenue), 2) AS min_order_value,
    ROUND(MAX(revenue), 2) AS max_order_value
FROM sales_transactions
GROUP BY sales_channel, region
ORDER BY average_order_value DESC;
