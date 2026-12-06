# Data Quality Validation Report

- **Generated At (UTC):** 2026-12-06T08:34:50.201282+00:00
- **Validation Engine:** `deterministic_expectation_suite`

## 1. Raw Dataset Inspection (Pre-Cleaning)
- **Total Rows Inspected:** 1,245
- **Valid Rows:** 1,112
- **Invalid Rows:** 133
- **Validation Success %:** 89.32%
- **Failed Rules:** 6 / 7

| Rule | Status | Failed Count | Details |
|---|---|---:|---|
| `required_columns_present` | PASS | 0 | All required columns present |
| `unique_order_ids` | FAIL | 90 | order_id must be non-null and unique |
| `positive_quantities` | FAIL | 8 | quantity must be numeric and > 0 |
| `valid_order_dates` | FAIL | 14 | order_date must be a valid calendar date |
| `non_negative_prices` | FAIL | 4 | unit_price and unit_cost must be >= 0 |
| `valid_payment_statuses` | FAIL | 10 | payment_status must be in ('Paid', 'Pending', 'Refunded', 'Failed') |
| `non_missing_customer_ids` | FAIL | 13 | customer_id must not be null or empty |

## 2. Post-ETL Dataset Validation (Loaded Warehouse)
- **Total Rows Inspected:** 1,150
- **Valid Rows:** 1,150
- **Invalid Rows:** 0
- **Validation Success %:** 100.00%
- **Overall Gate:** PASSED

| Rule | Status | Failed Count | Details |
|---|---|---:|---|
| `required_columns_present` | PASS | 0 | All required columns present |
| `unique_order_ids` | PASS | 0 | order_id must be non-null and unique |
| `positive_quantities` | PASS | 0 | quantity must be numeric and > 0 |
| `valid_order_dates` | PASS | 0 | order_date must be a valid calendar date |
| `non_negative_prices` | PASS | 0 | unit_price and unit_cost must be >= 0 |
| `valid_payment_statuses` | PASS | 0 | payment_status must be in ('Paid', 'Pending', 'Refunded', 'Failed') |
| `non_missing_customer_ids` | PASS | 0 | customer_id must not be null or empty |
| `valid_sales_calculations` | PASS | 0 | revenue == quantity*unit_price - discount and profit == revenue - total_cost |
