-- 11. Discount Impact Analysis on Margin and Order Volume
SELECT
    CASE
        WHEN discount = 0 THEN 'No Discount (0%)'
        WHEN discount_pct <= 5 THEN 'Low Discount (1-5%)'
        WHEN discount_pct <= 12 THEN 'Medium Discount (6-12%)'
        ELSE 'High Discount (>12%)'
    END AS discount_band,
    COUNT(DISTINCT order_id) AS order_count,
    SUM(quantity) AS units_sold,
    ROUND(SUM(gross_amount), 2) AS gross_sales,
    ROUND(SUM(discount), 2) AS total_discount_given,
    ROUND(SUM(revenue), 2) AS net_revenue,
    ROUND(SUM(profit), 2) AS net_profit,
    ROUND(CASE WHEN SUM(revenue) > 0 THEN (SUM(profit) / SUM(revenue)) * 100.0 ELSE 0 END, 2) AS avg_profit_margin_pct
FROM sales_transactions
GROUP BY discount_band
ORDER BY order_count DESC;
