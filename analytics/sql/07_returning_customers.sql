-- 07. Returning vs. One-Time (New) Customers Analysis
WITH customer_order_counts AS (
    SELECT
        customer_id,
        COUNT(DISTINCT order_id) AS order_count,
        SUM(revenue) AS customer_revenue,
        SUM(profit) AS customer_profit
    FROM sales_transactions
    GROUP BY customer_id
)
SELECT
    CASE WHEN order_count > 1 THEN 'Returning' ELSE 'One-Time / New' END AS customer_type,
    COUNT(*) AS customer_count,
    SUM(order_count) AS total_orders,
    ROUND(SUM(customer_revenue), 2) AS total_revenue,
    ROUND(SUM(customer_profit), 2) AS total_profit,
    ROUND(AVG(customer_revenue), 2) AS avg_customer_revenue
FROM customer_order_counts
GROUP BY customer_type
ORDER BY total_revenue DESC;
