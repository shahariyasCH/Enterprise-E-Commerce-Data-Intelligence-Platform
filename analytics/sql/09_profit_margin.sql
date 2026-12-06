-- 09. Profit Margin Tiers and Product Profitability
SELECT
    product_id,
    product_name,
    category,
    ROUND(SUM(revenue), 2) AS total_revenue,
    ROUND(SUM(total_cost), 2) AS total_cost,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(CASE WHEN SUM(revenue) > 0 THEN (SUM(profit) / SUM(revenue)) * 100.0 ELSE 0 END, 2) AS profit_margin_pct,
    CASE
        WHEN (SUM(profit) / NULLIF(SUM(revenue), 0)) * 100.0 >= 55 THEN 'High Margin (>=55%)'
        WHEN (SUM(profit) / NULLIF(SUM(revenue), 0)) * 100.0 >= 40 THEN 'Healthy Margin (40-55%)'
        ELSE 'Low Margin (<40%)'
    END AS margin_tier
FROM sales_transactions
GROUP BY product_id, product_name, category
ORDER BY profit_margin_pct DESC;
