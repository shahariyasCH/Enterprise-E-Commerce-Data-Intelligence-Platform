"""
Data Cleaning Module.

Handles column normalization, category standardization, duplicate order_id
removal, missing customer recovery/quarantine, date parsing, numeric coercion,
and business-rule filtering without silently corrupting invalid records.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from config import PIPELINE_CONFIG

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS: List[str] = [
    "order_id",
    "order_date",
    "customer_id",
    "customer_name",
    "product_id",
    "product_name",
    "category",
    "region",
    "sales_channel",
    "quantity",
    "unit_price",
    "unit_cost",
    "discount",
    "payment_status",
    "shipping_status",
]

CATEGORY_CANONICAL_MAP: Dict[str, str] = {
    "electronics": "Electronics",
    "elec.": "Electronics",
    "elec": "Electronics",
    "electronic": "Electronics",
    "apparel & fashion": "Apparel & Fashion",
    "apparel": "Apparel & Fashion",
    "fashion": "Apparel & Fashion",
    "clothing": "Apparel & Fashion",
    "home & kitchen": "Home & Kitchen",
    "home and kitchen": "Home & Kitchen",
    "home": "Home & Kitchen",
    "kitchen": "Home & Kitchen",
    "beauty & personal care": "Beauty & Personal Care",
    "beauty": "Beauty & Personal Care",
    "personal care": "Beauty & Personal Care",
    "sports & outdoors": "Sports & Outdoors",
    "sports & outdoor": "Sports & Outdoors",
    "sports": "Sports & Outdoors",
    "office & stationery": "Office & Stationery",
    "office supplies": "Office & Stationery",
    "office": "Office & Stationery",
}


@dataclass
class CleaningResult:
    cleaned_df: pd.DataFrame
    rejected_df: pd.DataFrame
    metrics: Dict[str, object] = field(default_factory=dict)


def normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize DataFrame column names to lowercase snake_case."""
    out = df.copy()
    out.columns = [
        str(col).strip().lower().replace(" ", "_").replace("-", "_")
        for col in out.columns
    ]
    return out


def standardize_category_value(val: object) -> str:
    """Map inconsistent category variants to canonical category names."""
    if pd.isna(val):
        return "Uncategorized"
    cleaned = str(val).strip()
    mapped = CATEGORY_CANONICAL_MAP.get(cleaned.lower())
    return mapped if mapped else cleaned


def clean_sales_data(
    raw_df: pd.DataFrame,
    customers_lookup: Optional[pd.DataFrame] = None,
) -> CleaningResult:
    """
    Clean raw e-commerce sales data and quarantine invalid/duplicate rows.

    Returns a CleaningResult with:
    - cleaned_df: validated, typed, deduplicated rows ready for transformation.
    - rejected_df: quarantined rows with a `rejection_reason` column.
    - metrics: counts of source, cleaned, duplicate, and rejected records.
    """
    df = normalize_column_names(raw_df)
    source_count = len(df)

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {missing_cols}")

    # Trim whitespace on string columns while preserving true nulls
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)
        df[col] = df[col].replace({"": np.nan, "nan": np.nan, "None": np.nan, "NULL": np.nan})

    rejected_frames: List[pd.DataFrame] = []

    def _quarantine(mask: pd.Series, reason: str, frame: pd.DataFrame) -> pd.DataFrame:
        if mask.any():
            bad = frame.loc[mask].copy()
            bad["rejection_reason"] = reason
            rejected_frames.append(bad)
            return frame.loc[~mask].copy()
        return frame

    # 1. Missing order_id
    df = _quarantine(df["order_id"].isna(), "missing_order_id", df)

    # 2. Duplicate order_id detection
    dup_mask = df.duplicated(subset=["order_id"], keep="first")
    duplicate_count = int(dup_mask.sum())
    df = _quarantine(dup_mask, "duplicate_order_id", df)

    # 3. Missing customer_id
    df = _quarantine(df["customer_id"].isna(), "missing_customer_id", df)

    # 4. Recover missing customer_name from customer dimension or fallback label
    recovered_names = 0
    missing_name_mask = df["customer_name"].isna()
    if missing_name_mask.any():
        if customers_lookup is not None and {"customer_id", "customer_name"}.issubset(customers_lookup.columns):
            name_map = (
                customers_lookup.dropna(subset=["customer_id", "customer_name"])
                .drop_duplicates("customer_id")
                .set_index("customer_id")["customer_name"]
                .to_dict()
            )
            df.loc[missing_name_mask, "customer_name"] = df.loc[missing_name_mask, "customer_id"].map(name_map)
        still_missing = df["customer_name"].isna()
        recovered_names = int(missing_name_mask.sum() - still_missing.sum())
        df.loc[still_missing, "customer_name"] = "Unknown Customer"

    # 5. Date parsing & validation
    parsed_dates = pd.to_datetime(df["order_date"], format="%Y-%m-%d", errors="coerce")
    # Retry flexible parsing only for rows not matching ISO format
    unparsed_mask = parsed_dates.isna() & df["order_date"].notna()
    if unparsed_mask.any():
        parsed_dates.loc[unparsed_mask] = pd.to_datetime(
            df.loc[unparsed_mask, "order_date"], format="mixed", errors="coerce"
        )
    df["order_date"] = parsed_dates
    df = _quarantine(df["order_date"].isna(), "invalid_order_date", df)

    # 6. Numeric conversion & validation
    for num_col in ("quantity", "unit_price", "unit_cost", "discount"):
        df[num_col] = pd.to_numeric(df[num_col], errors="coerce")

    df["discount"] = df["discount"].fillna(0.0)

    bad_qty_mask = df["quantity"].isna() | (df["quantity"] <= 0) | (df["quantity"] % 1 != 0)
    df = _quarantine(bad_qty_mask, "invalid_quantity", df)

    bad_price_mask = df["unit_price"].isna() | (df["unit_price"] < 0)
    df = _quarantine(bad_price_mask, "invalid_unit_price", df)

    bad_cost_mask = df["unit_cost"].isna() | (df["unit_cost"] < 0)
    df = _quarantine(bad_cost_mask, "invalid_unit_cost", df)

    bad_discount_mask = (df["discount"] < 0) | (df["discount"] > (df["quantity"] * df["unit_price"]))
    df = _quarantine(bad_discount_mask, "invalid_discount", df)

    # 7. Payment status validation
    df["payment_status"] = df["payment_status"].astype(str).str.strip().str.title()
    valid_pay = set(PIPELINE_CONFIG.valid_payment_statuses)
    bad_pay_mask = ~df["payment_status"].isin(valid_pay)
    df = _quarantine(bad_pay_mask, "invalid_payment_status", df)

    # 8. Shipping status normalization
    df["shipping_status"] = df["shipping_status"].fillna("Processing").astype(str).str.strip().str.title()

    # 9. Category standardization
    raw_categories = df["category"].copy()
    df["category"] = df["category"].apply(standardize_category_value)
    standardized_cat_count = int((raw_categories.astype(str) != df["category"].astype(str)).sum())

    # Final type enforcement
    df["quantity"] = df["quantity"].astype(int)
    df["unit_price"] = df["unit_price"].round(2).astype(float)
    df["unit_cost"] = df["unit_cost"].round(2).astype(float)
    df["discount"] = df["discount"].round(2).astype(float)
    df["order_date"] = df["order_date"].dt.strftime("%Y-%m-%d")

    rejected_df = pd.concat(rejected_frames, ignore_index=True) if rejected_frames else pd.DataFrame(
        columns=list(df.columns) + ["rejection_reason"]
    )
    rejection_breakdown = (
        rejected_df["rejection_reason"].value_counts().to_dict() if not rejected_df.empty else {}
    )

    metrics = {
        "source_records": source_count,
        "cleaned_records": len(df),
        "rejected_records": len(rejected_df),
        "duplicate_records": duplicate_count,
        "recovered_customer_names": recovered_names,
        "standardized_categories": standardized_cat_count,
        "rejection_breakdown": rejection_breakdown,
    }
    logger.info(
        "Cleaning complete: source=%d cleaned=%d rejected=%d duplicates=%d",
        source_count,
        len(df),
        len(rejected_df),
        duplicate_count,
    )
    return CleaningResult(cleaned_df=df.reset_index(drop=True), rejected_df=rejected_df, metrics=metrics)
