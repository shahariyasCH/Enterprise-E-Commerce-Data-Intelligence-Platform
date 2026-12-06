"""
Unit & Integration Tests for Extraction, Cleaning, Transformation, SQLite Loading,
SQL Analytics, and AI Analyst Fallback.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from ai_analytics.business_analyst import AIBusinessAnalyst
from analytics.kpi_calculations import compute_executive_kpis, run_all_sql_analytics
from database.sqlite_manager import SQLiteManager
from etl_pipeline import run_etl_pipeline
from ingestion.csv_extractor import extract_from_csv
from ingestion.data_generator import generate_synthetic_ecommerce_dataset
from processing.cleaning import clean_sales_data
from processing.transformations import calculate_financial_metrics, transform_sales_data


def test_synthetic_dataset_generation_exceeds_1000_records(tmp_path: Path) -> None:
    df, _ = generate_synthetic_ecommerce_dataset(
        num_records=1100, seed=123, inject_quality_issues=True, save_to_disk=False
    )
    assert len(df) >= 1100
    assert {"order_id", "order_date", "customer_id", "quantity", "unit_price", "unit_cost", "discount"}.issubset(df.columns)


def test_csv_extraction_preserves_raw_file(tmp_path: Path) -> None:
    sample_csv = tmp_path / "raw_test.csv"
    df = pd.DataFrame(
        [
            {
                "order_id": "ORD-1",
                "order_date": "2026-01-10",
                "customer_id": "CUST-1",
                "customer_name": "Alice Smith",
                "product_id": "PRD-1",
                "product_name": "Keyboard",
                "category": "Electronics",
                "region": "North America",
                "sales_channel": "Web Store",
                "quantity": 2,
                "unit_price": 100.0,
                "unit_cost": 50.0,
                "discount": 10.0,
                "payment_status": "Paid",
                "shipping_status": "Delivered",
            }
        ]
    )
    df.to_csv(sample_csv, index=False)
    original_bytes = sample_csv.read_bytes()

    result = extract_from_csv(sample_csv, archive_raw=False)
    assert result.row_count == 1
    assert sample_csv.read_bytes() == original_bytes


def test_cleaning_removes_duplicates_and_invalid_rows() -> None:
    raw = pd.DataFrame(
        [
            {
                "order_id": "ORD-100",
                "order_date": "2026-03-15",
                "customer_id": "CUST-1",
                "customer_name": "Alice",
                "product_id": "PRD-1",
                "product_name": "Item A",
                "category": "electronics",
                "region": "North America",
                "sales_channel": "Web Store",
                "quantity": "2",
                "unit_price": "50.00",
                "unit_cost": "25.00",
                "discount": "5.00",
                "payment_status": "Paid",
                "shipping_status": "Delivered",
            },
            # Duplicate order_id
            {
                "order_id": "ORD-100",
                "order_date": "2026-03-15",
                "customer_id": "CUST-1",
                "customer_name": "Alice",
                "product_id": "PRD-1",
                "product_name": "Item A",
                "category": "electronics",
                "region": "North America",
                "sales_channel": "Web Store",
                "quantity": "2",
                "unit_price": "50.00",
                "unit_cost": "25.00",
                "discount": "5.00",
                "payment_status": "Paid",
                "shipping_status": "Delivered",
            },
            # Invalid date
            {
                "order_id": "ORD-101",
                "order_date": "bad-date",
                "customer_id": "CUST-2",
                "customer_name": "Bob",
                "product_id": "PRD-1",
                "product_name": "Item A",
                "category": "Electronics",
                "region": "Europe",
                "sales_channel": "Web Store",
                "quantity": "1",
                "unit_price": "50.00",
                "unit_cost": "25.00",
                "discount": "0",
                "payment_status": "Paid",
                "shipping_status": "Delivered",
            },
            # Negative quantity
            {
                "order_id": "ORD-102",
                "order_date": "2026-03-16",
                "customer_id": "CUST-3",
                "customer_name": "Carol",
                "product_id": "PRD-1",
                "product_name": "Item A",
                "category": "Electronics",
                "region": "Europe",
                "sales_channel": "Web Store",
                "quantity": "-3",
                "unit_price": "50.00",
                "unit_cost": "25.00",
                "discount": "0",
                "payment_status": "Paid",
                "shipping_status": "Delivered",
            },
            # Invalid payment status
            {
                "order_id": "ORD-103",
                "order_date": "2026-03-17",
                "customer_id": "CUST-4",
                "customer_name": "Dan",
                "product_id": "PRD-1",
                "product_name": "Item A",
                "category": "Electronics",
                "region": "Europe",
                "sales_channel": "Web Store",
                "quantity": "1",
                "unit_price": "50.00",
                "unit_cost": "25.00",
                "discount": "0",
                "payment_status": "UNKNOWN",
                "shipping_status": "Delivered",
            },
        ]
    )

    res = clean_sales_data(raw)
    assert res.metrics["source_records"] == 5
    assert res.metrics["cleaned_records"] == 1
    assert res.metrics["duplicate_records"] == 1
    assert res.metrics["rejected_records"] == 4
    assert res.cleaned_df.iloc[0]["category"] == "Electronics"


def test_revenue_cost_profit_and_margin_formulas() -> None:
    df = pd.DataFrame(
        [
            {
                "order_id": "ORD-200",
                "order_date": "2026-04-01",
                "customer_id": "CUST-1",
                "customer_name": "Alice",
                "product_id": "PRD-1",
                "product_name": "Headphones",
                "category": "Electronics",
                "region": "North America",
                "sales_channel": "Web Store",
                "quantity": 3,
                "unit_price": 100.0,
                "unit_cost": 40.0,
                "discount": 30.0,
                "payment_status": "Paid",
                "shipping_status": "Delivered",
            }
        ]
    )
    out = calculate_financial_metrics(df)
    row = out.iloc[0]
    # Revenue = 3 * 100 - 30 = 270
    assert row["revenue"] == pytest.approx(270.0)
    # Total Cost = 3 * 40 = 120
    assert row["total_cost"] == pytest.approx(120.0)
    # Profit = 270 - 120 = 150
    assert row["profit"] == pytest.approx(150.0)
    # Profit Margin = (150 / 270) * 100 = 55.56
    assert row["profit_margin"] == pytest.approx(55.56)


def test_end_to_end_etl_and_sqlite_loading(tmp_path: Path) -> None:
    db_file = tmp_path / "test_ecommerce.db"
    summary = run_etl_pipeline(
        num_synthetic_records=1050,
        db_path=db_file,
    )
    assert summary["status"] == "SUCCESS"
    assert summary["processed_records"] >= 950
    assert summary["rejected_records"] > 0
    assert summary["duplicate_records"] > 0
    assert summary["quality_score"] == 100.0

    db = SQLiteManager(db_path=db_file)
    tx_df = db.query_df("SELECT * FROM sales_transactions;")
    assert len(tx_df) == summary["processed_records"]

    kpis = compute_executive_kpis(tx_df)
    assert kpis["total_revenue"] > 0
    assert kpis["total_profit"] != 0
    assert kpis["total_orders"] == len(tx_df)

    sql_results = run_all_sql_analytics(db_path=db_file, save_report=False)
    assert len(sql_results) == 12
    assert float(sql_results["01_overall_revenue_profit"].iloc[0]["total_revenue"]) == pytest.approx(
        kpis["total_revenue"], abs=0.05
    )

    analyst = AIBusinessAnalyst(db_path=db_file)
    ai_res = analyst.answer_question("What is our total revenue?")
    assert "Total Revenue" in ai_res["answer"]
