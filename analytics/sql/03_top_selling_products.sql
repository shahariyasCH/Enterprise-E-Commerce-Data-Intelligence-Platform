-- 03. Top-Selling Products by Revenue and Profit
SELECT
    product_id,
    product_name,
    category,
    COUNT(DISTINCT order_id) AS order_count,
    SUM(quantity) AS units_sold,
    ROUND(SUM(revenue), 2) AS total_revenue,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(CASE WHEN SUM(revenue) > 0 THEN (SUM(profit) / SUM(revenue)) * 100.0 ELSE 0 END, 2) AS profit_margin_pct
FROM sales_transactions
GROUP BY product_id, product_name, category
ORDER BY total_revenue DESC
LIMIT 10;
