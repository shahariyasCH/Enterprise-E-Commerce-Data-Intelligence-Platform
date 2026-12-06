"""
Synthetic E-Commerce Dataset Generator.

Generates realistic multi-year e-commerce transactions (>= 1,200 rows) across
customers, products, regions, and sales channels, while injecting controlled,
realistic data-quality issues so the ETL pipeline and Great Expectations
validation suite can detect, quarantine, and remediate them transparently.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

from config import PATHS

logger = logging.getLogger(__name__)

REGIONS_CATALOG = [
    {"region_id": "REG-01", "region": "North America", "country": "United States", "market_tier": "Tier 1"},
    {"region_id": "REG-02", "region": "Europe", "country": "United Kingdom", "market_tier": "Tier 1"},
    {"region_id": "REG-03", "region": "Asia Pacific", "country": "Singapore", "market_tier": "Tier 1"},
    {"region_id": "REG-04", "region": "Latin America", "country": "Brazil", "market_tier": "Tier 2"},
    {"region_id": "REG-05", "region": "Middle East & Africa", "country": "UAE", "market_tier": "Tier 2"},
]

PRODUCTS_CATALOG = [
    ("PRD-101", "Noise-Cancelling Headphones Pro", "Electronics", 249.99, 130.00),
    ("PRD-102", "4K Ultra-Wide Monitor 34\"", "Electronics", 549.00, 320.00),
    ("PRD-103", "Wireless Mechanical Keyboard", "Electronics", 139.50, 68.00),
    ("PRD-104", "Smart Fitness Watch Series X", "Electronics", 299.00, 155.00),
    ("PRD-105", "USB-C Thunderbolt Dock", "Electronics", 179.00, 88.00),
    ("PRD-201", "Merino Wool Crewneck Sweater", "Apparel & Fashion", 115.00, 46.00),
    ("PRD-202", "All-Weather Commuter Jacket", "Apparel & Fashion", 189.00, 79.00),
    ("PRD-203", "Everyday Performance Chinos", "Apparel & Fashion", 88.00, 34.00),
    ("PRD-204", "Leather Minimalist Sneakers", "Apparel & Fashion", 145.00, 58.00),
    ("PRD-301", "Precision Espresso Machine", "Home & Kitchen", 429.00, 225.00),
    ("PRD-302", "HEPA Smart Air Purifier", "Home & Kitchen", 219.00, 108.00),
    ("PRD-303", "Cast Iron Dutch Oven 6Qt", "Home & Kitchen", 129.00, 54.00),
    ("PRD-304", "Variable Temp Gooseneck Kettle", "Home & Kitchen", 95.00, 41.00),
    ("PRD-401", "Vitamin C Brightening Serum", "Beauty & Personal Care", 58.00, 16.00),
    ("PRD-402", "Hydro-Barrier Repair Cream", "Beauty & Personal Care", 64.00, 19.00),
    ("PRD-403", "Sonic Facial Cleansing Brush", "Beauty & Personal Care", 112.00, 42.00),
    ("PRD-501", "Carbon Trail Running Shoes", "Sports & Outdoors", 165.00, 74.00),
    ("PRD-502", "Adjustable Dumbbell Set 50lb", "Sports & Outdoors", 279.00, 145.00),
    ("PRD-503", "Insulated Alpine Backpack 30L", "Sports & Outdoors", 134.00, 56.00),
    ("PRD-601", "Ergonomic Mesh Task Chair", "Office & Stationery", 369.00, 185.00),
    ("PRD-602", "Dual-Motor Standing Desk Frame", "Office & Stationery", 449.00, 240.00),
    ("PRD-603", "Fountain Pen & Leather Journal Kit", "Office & Stationery", 72.00, 26.00),
]

FIRST_NAMES = [
    "Aarav", "Olivia", "Liam", "Sophia", "Noah", "Emma", "Ethan", "Ava",
    "Mateo", "Isabella", "Lucas", "Mia", "Kenji", "Chloe", "Zara", "Daniel",
    "Priya", "Henrik", "Fatima", "Benjamin", "Elena", "Marcus", "Hannah", "Leo",
]

LAST_NAMES = [
    "Patel", "Johnson", "Williams", "Chen", "Rodriguez", "Kim", "Muller", "Singh",
    "Okafor", "Garcia", "Tanaka", "Brown", "Sato", "Anderson", "Al-Mansoor", "Silva",
    "Martin", "Thompson", "Lee", "Wright", "Kowalski", "Hernandez", "Clark", "Evans",
]

SALES_CHANNELS = ["Web Store", "Mobile App", "Marketplace", "Social Commerce", "B2B Direct"]
CHANNEL_WEIGHTS = [0.40, 0.25, 0.18, 0.10, 0.07]

REGION_NAMES = [r["region"] for r in REGIONS_CATALOG]
REGION_WEIGHTS = [0.36, 0.28, 0.20, 0.10, 0.06]

PAYMENT_STATUSES = ["Paid", "Pending", "Refunded", "Failed"]
PAYMENT_WEIGHTS = [0.84, 0.07, 0.05, 0.04]

SHIPPING_STATUSES = ["Delivered", "Shipped", "Processing", "Cancelled", "Returned"]

CUSTOMER_SEGMENTS = ["Enterprise", "VIP", "Regular", "New"]


def generate_customers_dimension(num_customers: int = 240, seed: int = 42) -> pd.DataFrame:
    """Create a realistic customer master table."""
    rng = np.random.default_rng(seed)
    rows = []
    base_signup = datetime(2023, 1, 1)
    for idx in range(1, num_customers + 1):
        first = FIRST_NAMES[idx % len(FIRST_NAMES)]
        last = LAST_NAMES[(idx * 7) % len(LAST_NAMES)]
        full_name = f"{first} {last}"
        cid = f"CUST-{1000 + idx}"
        email = f"{first.lower()}.{last.lower()}.{idx}@example-retail.com"
        region = rng.choice(REGION_NAMES, p=REGION_WEIGHTS)
        segment = rng.choice(CUSTOMER_SEGMENTS, p=[0.10, 0.20, 0.50, 0.20])
        signup_date = (base_signup + timedelta(days=int(rng.integers(0, 900)))).strftime("%Y-%m-%d")
        rows.append(
            {
                "customer_id": cid,
                "customer_name": full_name,
                "email": email,
                "segment": segment,
                "region": region,
                "signup_date": signup_date,
            }
        )
    return pd.DataFrame(rows)


def generate_products_dimension() -> pd.DataFrame:
    """Create the product catalog table."""
    rows = []
    for pid, name, category, price, cost in PRODUCTS_CATALOG:
        rows.append(
            {
                "product_id": pid,
                "product_name": name,
                "category": category,
                "unit_price": price,
                "unit_cost": cost,
            }
        )
    return pd.DataFrame(rows)


def generate_regions_dimension() -> pd.DataFrame:
    """Create the geographic regions reference table."""
    return pd.DataFrame(REGIONS_CATALOG)


def generate_synthetic_ecommerce_dataset(
    num_records: int = 1200,
    seed: int = 42,
    inject_quality_issues: bool = True,
    save_to_disk: bool = True,
) -> Tuple[pd.DataFrame, Dict[str, Path]]:
    """
    Generate synthetic e-commerce sales transactions plus dimension catalogs.

    Generates `num_records` clean base transactions across 2025-01-01 to 2026-11-30
    (enabling monthly, daily, and year-over-year analytics), then optionally injects
    duplicate transactions, missing customers, invalid dates, negative/non-numeric
    numbers, invalid payment statuses, and inconsistent category casing/typos.
    """
    PATHS.ensure_directories()
    rng = np.random.default_rng(seed)

    customers_df = generate_customers_dimension(num_customers=240, seed=seed)
    products_df = generate_products_dimension()
    regions_df = generate_regions_dimension()

    start_date = datetime(2025, 1, 1)
    end_date = datetime(2026, 11, 30)
    total_days = (end_date - start_date).days

    records = []
    for i in range(1, num_records + 1):
        # Seasonal uplift in Q4 (Oct-Dec) and steady growth in 2026
        day_offset = int(rng.integers(0, total_days + 1))
        order_dt = start_date + timedelta(days=day_offset)

        # Bias toward higher activity in 2026 and Nov/Dec
        if order_dt.month in (11, 12) and rng.random() < 0.35:
            pass
        elif order_dt.year == 2025 and rng.random() < 0.15:
            order_dt = order_dt + timedelta(days=365)
            if order_dt > end_date:
                order_dt = end_date - timedelta(days=int(rng.integers(0, 30)))

        cust = customers_df.iloc[int(rng.integers(0, len(customers_df)))]
        prod = products_df.iloc[int(rng.integers(0, len(products_df)))]

        channel = str(rng.choice(SALES_CHANNELS, p=CHANNEL_WEIGHTS))
        region = str(cust["region"]) if rng.random() < 0.85 else str(rng.choice(REGION_NAMES, p=REGION_WEIGHTS))

        qty = int(rng.choice([1, 1, 1, 2, 2, 3, 4, 5, 8], p=[0.36, 0.12, 0.10, 0.16, 0.08, 0.08, 0.05, 0.03, 0.02]))
        if channel == "B2B Direct":
            qty += int(rng.integers(2, 8))

        unit_price = round(float(prod["unit_price"]) * float(rng.uniform(0.95, 1.05)), 2)
        unit_cost = float(prod["unit_cost"])

        # Discount between 0% and 20% of gross price
        discount_rate = float(rng.choice([0.0, 0.0, 0.05, 0.10, 0.15, 0.20], p=[0.42, 0.15, 0.15, 0.14, 0.09, 0.05]))
        discount = round(qty * unit_price * discount_rate, 2)

        payment_status = str(rng.choice(PAYMENT_STATUSES, p=PAYMENT_WEIGHTS))
        if payment_status == "Paid":
            shipping_status = str(rng.choice(["Delivered", "Shipped", "Processing"], p=[0.78, 0.15, 0.07]))
        elif payment_status == "Pending":
            shipping_status = "Processing"
        elif payment_status == "Refunded":
            shipping_status = "Returned"
        else:
            shipping_status = "Cancelled"

        records.append(
            {
                "order_id": f"ORD-{20250000 + i}",
                "order_date": order_dt.strftime("%Y-%m-%d"),
                "customer_id": cust["customer_id"],
                "customer_name": cust["customer_name"],
                "product_id": prod["product_id"],
                "product_name": prod["product_name"],
                "category": prod["category"],
                "region": region,
                "sales_channel": channel,
                "quantity": qty,
                "unit_price": unit_price,
                "unit_cost": unit_cost,
                "discount": discount,
                "payment_status": payment_status,
                "shipping_status": shipping_status,
            }
        )

    df = pd.DataFrame(records)

    if inject_quality_issues:
        # 1. Inconsistent category names (recoverable by cleaning/standardization)
        inconsistent_map = {
            "Electronics": ["electronics", "ELECTRONICS", "Elec."],
            "Apparel & Fashion": ["apparel & fashion", "Apparel", "fashion"],
            "Home & Kitchen": ["home & kitchen", "Home and Kitchen", "HOME & KITCHEN"],
            "Beauty & Personal Care": ["beauty & personal care", "Beauty"],
            "Sports & Outdoors": ["sports & outdoors", "Sports & Outdoor"],
            "Office & Stationery": ["office & stationery", "Office Supplies"],
        }
        cat_indices = rng.choice(df.index, size=min(60, len(df) // 20), replace=False)
        for idx in cat_indices:
            orig = df.at[idx, "category"]
            df.at[idx, "category"] = str(rng.choice(inconsistent_map[orig]))

        # 2. Missing customer information (some customer_name missing -> recoverable from customer_id;
        #    some customer_id missing -> quarantined/rejected or flagged)
        missing_name_idx = rng.choice(df.index, size=18, replace=False)
        df.loc[missing_name_idx, "customer_name"] = None

        missing_cid_idx = rng.choice(df.index.difference(missing_name_idx), size=12, replace=False)
        df.loc[missing_cid_idx, "customer_id"] = None

        # 3. Invalid dates (unrecoverable -> rejected)
        used = set(missing_name_idx) | set(missing_cid_idx)
        avail = df.index.difference(list(used))
        invalid_date_idx = rng.choice(avail, size=12, replace=False)
        bad_dates = ["invalid-date", "2026-13-45", "N/A", "", "2025/99/01"]
        for i_pos, idx in enumerate(invalid_date_idx):
            df.at[idx, "order_date"] = bad_dates[i_pos % len(bad_dates)]
        used.update(invalid_date_idx)

        # 4. Incorrect numeric values (negative qty, zero qty, negative price, string in qty, discount > gross)
        avail = df.index.difference(list(used))
        bad_num_idx = rng.choice(avail, size=16, replace=False)
        df["quantity"] = df["quantity"].astype(object)
        df["unit_price"] = df["unit_price"].astype(object)
        for pos, idx in enumerate(bad_num_idx):
            mode = pos % 4
            if mode == 0:
                df.at[idx, "quantity"] = -int(rng.integers(1, 5))
            elif mode == 1:
                df.at[idx, "quantity"] = "bad_qty"
            elif mode == 2:
                df.at[idx, "unit_price"] = -round(float(rng.uniform(10, 100)), 2)
            else:
                df.at[idx, "discount"] = 99999.99
        used.update(bad_num_idx)

        # 5. Invalid payment statuses
        avail = df.index.difference(list(used))
        bad_pay_idx = rng.choice(avail, size=10, replace=False)
        bad_statuses = ["UNKNOWN", "ERR_TIMEOUT", "Chargeback?", ""]
        for pos, idx in enumerate(bad_pay_idx):
            df.at[idx, "payment_status"] = bad_statuses[pos % len(bad_statuses)]

        # 6. Duplicate transactions (exact and same order_id duplicates)
        dup_rows = df.sample(n=45, random_state=seed)
        df = pd.concat([df, dup_rows], ignore_index=True)

        # Shuffle rows to simulate realistic un-ordered raw ingestion
        df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    output_paths: Dict[str, Path] = {}
    if save_to_disk:
        raw_sales_path = PATHS.raw_dir / "raw_ecommerce_sales.csv"
        sample_sales_path = PATHS.sample_dir / "sample_ecommerce_sales.csv"
        customers_path = PATHS.sample_dir / "customers.csv"
        products_path = PATHS.sample_dir / "products.csv"
        regions_path = PATHS.sample_dir / "regions.csv"

        df.to_csv(raw_sales_path, index=False)
        df.to_csv(sample_sales_path, index=False)
        customers_df.to_csv(customers_path, index=False)
        products_df.to_csv(products_path, index=False)
        regions_df.to_csv(regions_path, index=False)

        output_paths = {
            "raw_sales": raw_sales_path,
            "sample_sales": sample_sales_path,
            "customers": customers_path,
            "products": products_path,
            "regions": regions_path,
        }
        logger.info("Generated %d raw sales records at %s", len(df), raw_sales_path)

    return df, output_paths


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    dataframe, paths = generate_synthetic_ecommerce_dataset()
    print(f"Generated {len(dataframe)} records. Files: { {k: str(v) for k, v in paths.items()} }")
