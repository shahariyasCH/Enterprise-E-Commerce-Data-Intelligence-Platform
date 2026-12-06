-- 06. Customer Lifetime Value (CLV) Ranking
SELECT
    st.customer_id,
    st.customer_name,
    COALESCE(c.segment, 'Regular') AS customer_segment,
    st.region,
    COUNT(DISTINCT st.order_id) AS total_orders,
    SUM(st.quantity) AS total_units,
    ROUND(SUM(st.revenue), 2) AS lifetime_revenue,
    ROUND(SUM(st.profit), 2) AS lifetime_profit,
    ROUND(AVG(st.revenue), 2) AS avg_order_value,
    MIN(st.order_date) AS first_order_date,
    MAX(st.order_date) AS last_order_date
FROM sales_transactions st
LEFT JOIN customers c ON st.customer_id = c.customer_id
GROUP BY st.customer_id, st.customer_name, c.segment, st.region
ORDER BY lifetime_revenue DESC
LIMIT 25;
