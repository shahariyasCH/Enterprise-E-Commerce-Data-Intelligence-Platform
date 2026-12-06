"""
Business Transformations Module.

Computes financial metrics (revenue, total_cost, profit, profit_margin),
derives calendar attributes, and builds both the operational relational tables
(customers, products, regions, orders, order_items, sales_transactions) and
star-schema analytical tables (dim_customers, dim_products, dim_regions,
dim_dates, fact_sales).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Dict, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


@dataclass
class TransformedDataset:
    sales_transactions: pd.DataFrame
    customers: pd.DataFrame
    products: pd.DataFrame
    regions: pd.DataFrame
    orders: pd.DataFrame
    order_items: pd.DataFrame
    dim_dates: pd.DataFrame


def calculate_financial_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply deterministic e-commerce financial formulas:
    - Gross Amount  = Quantity * Unit Price
    - Revenue       = Quantity * Unit Price - Discount
    - Total Cost    = Quantity * Unit Cost
    - Profit        = Revenue - Total Cost
    - Profit Margin = (Profit / Revenue) * 100  (0.0 when Revenue == 0)
    """
    out = df.copy()
    qty = out["quantity"].astype(float)
    unit_price = out["unit_price"].astype(float)
    unit_cost = out["unit_cost"].astype(float)
    discount = out["discount"].astype(float)

    out["gross_amount"] = (qty * unit_price).round(2)
    out["revenue"] = (out["gross_amount"] - discount).round(2)
    out["total_cost"] = (qty * unit_cost).round(2)
    out["profit"] = (out["revenue"] - out["total_cost"]).round(2)
    out["profit_margin"] = np.where(
        out["revenue"] > 0,
        ((out["profit"] / out["revenue"]) * 100.0).round(2),
        0.0,
    )
    return out


def transform_sales_data(
    cleaned_df: pd.DataFrame,
    customers_ref: Optional[pd.DataFrame] = None,
    products_ref: Optional[pd.DataFrame] = None,
    regions_ref: Optional[pd.DataFrame] = None,
) -> TransformedDataset:
    """
    Transform cleaned transaction records into enriched transactions and
    normalized relational/star-schema tables.
    """
    tx = calculate_financial_metrics(cleaned_df)

    dt_series = pd.to_datetime(tx["order_date"])
    tx["order_year"] = dt_series.dt.year
    tx["order_month"] = dt_series.dt.month
    tx["order_quarter"] = "Q" + dt_series.dt.quarter.astype(str)
    tx["year_month"] = dt_series.dt.strftime("%Y-%m")
    tx["day_of_week"] = dt_series.dt.day_name()
    tx["discount_pct"] = np.where(
        tx["gross_amount"] > 0,
        ((tx["discount"] / tx["gross_amount"]) * 100.0).round(2),
        0.0,
    )

    # Customers table
    if customers_ref is not None and not customers_ref.empty:
        customers = customers_ref.copy()
        # Include any customer_ids present in transactions but missing in reference
        tx_custs = tx[["customer_id", "customer_name", "region"]].drop_duplicates("customer_id")
        missing_c = tx_custs[~tx_custs["customer_id"].isin(customers["customer_id"])].copy()
        if not missing_c.empty:
            missing_c["email"] = missing_c["customer_id"].str.lower() + "@example-retail.com"
            missing_c["segment"] = "Regular"
            missing_c["signup_date"] = tx["order_date"].min()
            customers = pd.concat([customers, missing_c], ignore_index=True)
    else:
        customers = (
            tx.sort_values("order_date")
            .groupby("customer_id", as_index=False)
            .agg(
                customer_name=("customer_name", "first"),
                region=("region", "first"),
                signup_date=("order_date", "min"),
            )
        )
        customers["email"] = customers["customer_id"].str.lower() + "@example-retail.com"
        customers["segment"] = "Regular"

    # Products table
    if products_ref is not None and not products_ref.empty:
        products = products_ref.copy()
    else:
        products = (
            tx.groupby("product_id", as_index=False)
            .agg(
                product_name=("product_name", "first"),
                category=("category", "first"),
                unit_price=("unit_price", "median"),
                unit_cost=("unit_cost", "median"),
            )
        )

    # Regions table
    if regions_ref is not None and not regions_ref.empty:
        regions = regions_ref.copy()
    else:
        unique_regions = sorted(tx["region"].dropna().unique())
        regions = pd.DataFrame(
            [
                {
                    "region_id": f"REG-{i + 1:02d}",
                    "region": reg,
                    "country": "Global",
                    "market_tier": "Tier 1",
                }
                for i, reg in enumerate(unique_regions)
            ]
        )

    region_id_map: Dict[str, str] = dict(zip(regions["region"], regions["region_id"]))
    tx["region_id"] = tx["region"].map(region_id_map).fillna("REG-99")

    # Orders table
    orders = tx[
        [
            "order_id",
            "order_date",
            "customer_id",
            "region_id",
            "region",
            "sales_channel",
            "payment_status",
            "shipping_status",
        ]
    ].copy()

    # Order items table
    order_items = tx[
        [
            "order_id",
            "product_id",
            "quantity",
            "unit_price",
            "unit_cost",
            "discount",
            "gross_amount",
            "revenue",
            "total_cost",
            "profit",
            "profit_margin",
        ]
    ].copy()
    order_items.insert(0, "order_item_id", [f"ITEM-{i + 1:06d}" for i in range(len(order_items))])

    # Date dimension table
    unique_dates = pd.to_datetime(sorted(tx["order_date"].unique()))
    dim_dates = pd.DataFrame(
        {
            "date_key": unique_dates.strftime("%Y-%m-%d"),
            "year": unique_dates.year,
            "quarter": ["Q" + str(q) for q in unique_dates.quarter],
            "month": unique_dates.month,
            "month_name": unique_dates.strftime("%B"),
            "year_month": unique_dates.strftime("%Y-%m"),
            "day": unique_dates.day,
            "day_of_week": unique_dates.day_name(),
            "is_weekend": unique_dates.day_of_week >= 5,
        }
    )

    logger.info(
        "Transformed %d sales transactions across %d customers, %d products, %d regions",
        len(tx),
        len(customers),
        len(products),
        len(regions),
    )
    return TransformedDataset(
        sales_transactions=tx,
        customers=customers,
        products=products,
        regions=regions,
        orders=orders,
        order_items=order_items,
        dim_dates=dim_dates,
    )
