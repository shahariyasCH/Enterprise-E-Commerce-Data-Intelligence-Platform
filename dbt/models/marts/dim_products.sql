SELECT
    product_id,
    product_name,
    category,
    catalog_unit_price AS unit_price,
    catalog_unit_cost AS unit_cost,
    ROUND(catalog_unit_price - catalog_unit_cost, 2) AS unit_margin
FROM {{ ref('stg_products') }}
