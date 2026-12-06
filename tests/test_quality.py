"""
Unit Tests for Data Quality Validation Engine and Report Generation.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from quality.quality_report import save_quality_report
from quality.validation import validate_sales_dataset


def _valid_sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "order_id": "ORD-1",
                "order_date": "2026-05-10",
                "customer_id": "CUST-1",
                "customer_name": "Alice",
                "product_id": "PRD-1",
                "product_name": "Monitor",
                "category": "Electronics",
                "region": "North America",
                "sales_channel": "Web Store",
                "quantity": 2,
                "unit_price": 200.0,
                "unit_cost": 100.0,
                "discount": 20.0,
                "payment_status": "Paid",
                "shipping_status": "Delivered",
                "revenue": 380.0,
                "total_cost": 200.0,
                "profit": 180.0,
            }
        ]
    )


def test_valid_dataset_passes_all_quality_rules() -> None:
    df = _valid_sample_df()
    summary = validate_sales_dataset(df, check_financials=True)
    assert summary.passed is True
    assert summary.success_percentage == 100.0
    assert summary.rules_failed == 0


def test_quality_catches_duplicates_bad_math_and_invalid_values() -> None:
    df = _valid_sample_df()
    bad = df.copy()
    bad.loc[0, "quantity"] = -5
    bad.loc[0, "unit_price"] = -10.0
    bad.loc[0, "order_date"] = "not-a-date"
    bad.loc[0, "payment_status"] = "BOGUS"
    bad.loc[0, "customer_id"] = None
    bad.loc[0, "revenue"] = 9999.0  # breaks financial formula

    combined = pd.concat([df, bad], ignore_index=True)  # also duplicates ORD-1
    summary = validate_sales_dataset(combined, check_financials=True)

    assert summary.passed is False
    assert summary.rules_failed >= 6
    failed_names = {r["rule_name"] for r in summary.failed_rules}
    assert "unique_order_ids" in failed_names
    assert "positive_quantities" in failed_names
    assert "valid_order_dates" in failed_names
    assert "non_negative_prices" in failed_names
    assert "valid_payment_statuses" in failed_names
    assert "non_missing_customer_ids" in failed_names
    assert "valid_sales_calculations" in failed_names


def test_save_quality_report_writes_json_and_markdown(tmp_path: Path) -> None:
    df = _valid_sample_df()
    summary = validate_sales_dataset(df, check_financials=True)
    paths = save_quality_report(
        raw_summary=summary,
        cleaned_summary=summary,
        cleaning_metrics={"source_records": 1, "cleaned_records": 1},
        output_dir=tmp_path,
    )
    assert paths["json"].exists()
    assert paths["markdown"].exists()
    parsed = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert parsed["post_etl_validation"]["success_percentage"] == 100.0
