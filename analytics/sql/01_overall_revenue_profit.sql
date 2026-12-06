-- 01. Overall Revenue, Cost, Profit, and Margin Summary
SELECT
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(DISTINCT customer_id) AS total_customers,
    SUM(quantity) AS total_units_sold,
    ROUND(SUM(gross_amount), 2) AS gross_revenue,
    ROUND(SUM(discount), 2) AS total_discounts,
    ROUND(SUM(revenue), 2) AS total_revenue,
    ROUND(SUM(total_cost), 2) AS total_cost,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(CASE WHEN SUM(revenue) > 0 THEN (SUM(profit) / SUM(revenue)) * 100.0 ELSE 0 END, 2) AS overall_profit_margin_pct,
    ROUND(AVG(revenue), 2) AS average_order_value
FROM sales_transactions;
