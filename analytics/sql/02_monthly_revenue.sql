-- 02. Monthly Revenue, Profit, and Order Trends
SELECT
    year_month,
    order_year,
    order_month,
    COUNT(DISTINCT order_id) AS total_orders,
    SUM(quantity) AS units_sold,
    ROUND(SUM(revenue), 2) AS monthly_revenue,
    ROUND(SUM(total_cost), 2) AS monthly_cost,
    ROUND(SUM(profit), 2) AS monthly_profit,
    ROUND(CASE WHEN SUM(revenue) > 0 THEN (SUM(profit) / SUM(revenue)) * 100.0 ELSE 0 END, 2) AS profit_margin_pct
FROM sales_transactions
GROUP BY year_month, order_year, order_month
ORDER BY year_month ASC;
