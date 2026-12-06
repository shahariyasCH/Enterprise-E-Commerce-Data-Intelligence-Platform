# Data Dictionary

## 1. Raw & Cleaned Sales Schema (`sales_transactions`)

| Column | Type | Formula / Rule | Description |
|---|---|---|---|
| `order_id` | TEXT (PK) | Unique, non-null | Unique order transaction identifier (`ORD-XXXXXXXX`) |
| `order_date` | TEXT (ISO Date) | `YYYY-MM-DD`, valid calendar date | Transaction date |
| `order_year` | INTEGER | Extracted from `order_date` | Calendar year |
| `order_month` | INTEGER | 1–12 | Calendar month number |
| `order_quarter` | TEXT | `Q1`–`Q4` | Calendar quarter |
| `year_month` | TEXT | `YYYY-MM` | Year-month bucket for trend reporting |
| `day_of_week` | TEXT | Monday–Sunday | Day name |
| `customer_id` | TEXT (FK) | Non-null | Customer identifier (`CUST-XXXX`) |
| `customer_name` | TEXT | Recovered from lookup if null | Customer full name |
| `product_id` | TEXT (FK) | Non-null | Product SKU identifier (`PRD-XXX`) |
| `product_name` | TEXT | Non-null | Product display name |
| `category` | TEXT | Standardized canonical category | Product category (`Electronics`, `Apparel & Fashion`, `Home & Kitchen`, `Beauty & Personal Care`, `Sports & Outdoors`, `Office & Stationery`) |
| `region_id` | TEXT (FK) | Mapped from `regions` | Region surrogate key (`REG-01`–`REG-05`) |
| `region` | TEXT | Non-null | Geographic sales region |
| `sales_channel` | TEXT | Non-null | Acquisition channel (`Web Store`, `Mobile App`, `Marketplace`, `Social Commerce`, `B2B Direct`) |
| `quantity` | INTEGER | `> 0` | Units purchased |
| `unit_price` | REAL | `>= 0` | Selling price per unit |
| `unit_cost` | REAL | `>= 0` | Cost per unit |
| `discount` | REAL | `>= 0` and `<= quantity * unit_price` | Order discount amount |
| `discount_pct` | REAL | `(discount / gross_amount) * 100` | Discount percentage |
| `gross_amount` | REAL | `quantity * unit_price` | Pre-discount order value |
| `revenue` | REAL | `quantity * unit_price - discount` | Net realized revenue |
| `total_cost` | REAL | `quantity * unit_cost` | Total COGS |
| `profit` | REAL | `revenue - total_cost` | Net profit |
| `profit_margin` | REAL | `(profit / revenue) * 100` | Profit margin percentage |
| `payment_status` | TEXT | `Paid`, `Pending`, `Refunded`, `Failed` | Payment settlement status |
| `shipping_status` | TEXT | `Delivered`, `Shipped`, `Processing`, `Cancelled`, `Returned` | Fulfillment status |

## 2. Relational & Star-Schema Tables

- `customers` / `dim_customers`: Customer master (`customer_id`, `customer_name`, `email`, `segment`, `region`, `signup_date`)
- `products` / `dim_products`: Product catalog (`product_id`, `product_name`, `category`, `unit_price`, `unit_cost`)
- `regions` / `dim_regions`: Geography lookup (`region_id`, `region`, `country`, `market_tier`)
- `dim_dates`: Calendar dimension (`date_key`, `year`, `quarter`, `month`, `month_name`, `year_month`, `day`, `day_of_week`, `is_weekend`)
- `orders`: Order headers (`order_id`, `order_date`, `customer_id`, `region_id`, `sales_channel`, `payment_status`, `shipping_status`)
- `order_items`: Order line financials (`order_item_id`, `order_id`, `product_id`, `quantity`, `unit_price`, `unit_cost`, `discount`, `gross_amount`, `revenue`, `total_cost`, `profit`, `profit_margin`)
- `fact_sales`: Analytical view joining `order_items` and `orders`
- `pipeline_runs`: ETL execution audit log
- `rejected_records`: Quarantined invalid/duplicate records with `rejection_reason`
