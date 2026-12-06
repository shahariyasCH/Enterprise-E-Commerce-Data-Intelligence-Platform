WITH source_products AS (
    SELECT * FROM {{ source('raw_ecommerce', 'products') }}
)

SELECT
    TRIM(product_id) AS product_id,
    TRIM(product_name) AS product_name,
    TRIM(category) AS category,
    CAST(unit_price AS NUMBER(12, 2)) AS catalog_unit_price,
    CAST(unit_cost AS NUMBER(12, 2)) AS catalog_unit_cost
FROM source_products
WHERE product_id IS NOT NULL
