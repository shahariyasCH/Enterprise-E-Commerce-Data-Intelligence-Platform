WITH dates AS (
    SELECT DISTINCT order_date AS date_key
    FROM {{ ref('stg_orders') }}
)

SELECT
    date_key,
    EXTRACT(YEAR FROM date_key) AS year,
    CONCAT('Q', EXTRACT(QUARTER FROM date_key)) AS quarter,
    EXTRACT(MONTH FROM date_key) AS month,
    TO_CHAR(date_key, 'MMMM') AS month_name,
    TO_CHAR(date_key, 'YYYY-MM') AS year_month,
    EXTRACT(DAY FROM date_key) AS day,
    TO_CHAR(date_key, 'Day') AS day_of_week
FROM dates
