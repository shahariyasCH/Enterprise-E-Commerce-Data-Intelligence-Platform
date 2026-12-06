WITH source_data AS (
    SELECT * FROM {{ source('raw_ecommerce', 'raw_ecommerce_sales') }}
),

deduplicated AS (
    SELECT
        TRIM(order_id) AS order_id,
        TRY_TO_DATE(TRIM(order_date)) AS order_date,
        TRIM(customer_id) AS customer_id,
        COALESCE(NULLIF(TRIM(customer_name), ''), 'Unknown Customer') AS customer_name,
        TRIM(product_id) AS product_id,
        TRIM(product_name) AS product_name,
        CASE LOWER(TRIM(category))
            WHEN 'electronics' THEN 'Electronics'
            WHEN 'elec.' THEN 'Electronics'
            WHEN 'apparel' THEN 'Apparel & Fashion'
            WHEN 'fashion' THEN 'Apparel & Fashion'
            WHEN 'home and kitchen' THEN 'Home & Kitchen'
            WHEN 'beauty' THEN 'Beauty & Personal Care'
            WHEN 'sports & outdoor' THEN 'Sports & Outdoors'
            WHEN 'office supplies' THEN 'Office & Stationery'
            ELSE INITCAP(TRIM(category))
        END AS category,
        TRIM(region) AS region,
        TRIM(sales_channel) AS sales_channel,
        TRY_CAST(quantity AS INTEGER) AS quantity,
        TRY_CAST(unit_price AS NUMBER(12, 2)) AS unit_price,
        TRY_CAST(unit_cost AS NUMBER(12, 2)) AS unit_cost,
        COALESCE(TRY_CAST(discount AS NUMBER(12, 2)), 0.00) AS discount,
        INITCAP(TRIM(payment_status)) AS payment_status,
        INITCAP(TRIM(shipping_status)) AS shipping_status,
        ROW_NUMBER() OVER (PARTITION BY TRIM(order_id) ORDER BY ingested_at DESC) AS rn
    FROM source_data
    WHERE order_id IS NOT NULL
      AND customer_id IS NOT NULL
)

SELECT
    order_id,
    order_date,
    customer_id,
    customer_name,
    product_id,
    product_name,
    category,
    region,
    sales_channel,
    quantity,
    unit_price,
    unit_cost,
    discount,
    payment_status,
    shipping_status
FROM deduplicated
WHERE rn = 1
  AND order_date IS NOT NULL
  AND quantity > 0
  AND unit_price >= 0
  AND unit_cost >= 0
  AND payment_status IN ('Paid', 'Pending', 'Refunded', 'Failed')
