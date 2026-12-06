WITH source_customers AS (
    SELECT * FROM {{ source('raw_ecommerce', 'customers') }}
)

SELECT
    TRIM(customer_id) AS customer_id,
    TRIM(customer_name) AS customer_name,
    LOWER(TRIM(email)) AS email,
    COALESCE(TRIM(segment), 'Regular') AS segment,
    TRIM(region) AS region,
    TRY_TO_DATE(signup_date) AS signup_date
FROM source_customers
WHERE customer_id IS NOT NULL
