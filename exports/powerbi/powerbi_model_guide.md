# Power BI Data Model & Relationship Guide

Load the CSV files from `exports/powerbi/` into Power BI Desktop (`Get Data -> Text/CSV`) and configure the following star-schema relationships:

| Fact Table | Fact Column | Dimension Table | Dimension Column | Cardinality | Cross-Filter |
|---|---|---|---|---|---|
| `fact_sales` | `customer_id` | `dim_customers` | `customer_id` | Many-to-One (`*:1`) | Single |
| `fact_sales` | `product_id` | `dim_products` | `product_id` | Many-to-One (`*:1`) | Single |
| `fact_sales` | `region_id` | `dim_regions` | `region_id` | Many-to-One (`*:1`) | Single |
| `fact_sales` | `date_key` | `dim_dates` | `date_key` | Many-to-One (`*:1`) | Single |

## Recommended DAX Measures

```dax
Total Revenue = SUM(fact_sales[revenue])
Total Cost = SUM(fact_sales[total_cost])
Total Profit = SUM(fact_sales[profit])
Profit Margin % = DIVIDE([Total Profit], [Total Revenue], 0)
Total Orders = DISTINCTCOUNT(fact_sales[order_id])
Average Order Value = DIVIDE([Total Revenue], [Total Orders], 0)
```
