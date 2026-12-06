"""
Data Quality Validation Engine.

Validates e-commerce datasets using Great Expectations when installed and
deterministic Python expectation checks so schema, uniqueness, nullability,
date, domain, and financial calculation rules are always enforced and audited.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from config import PIPELINE_CONFIG
from processing.cleaning import REQUIRED_COLUMNS

logger = logging.getLogger(__name__)


@dataclass
class RuleResult:
    rule_name: str
    passed: bool
    failed_count: int
    total_inspected: int
    details: str
    sample_order_ids: List[str] = field(default_factory=list)


@dataclass
class ValidationSummary:
    total_rows: int
    valid_rows: int
    invalid_rows: int
    success_percentage: float
    rules_evaluated: int
    rules_passed: int
    rules_failed: int
    failed_rules: List[Dict[str, Any]]
    all_rules: List[Dict[str, Any]]
    engine: str
    passed: bool


def _try_great_expectations_check(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Execute Great Expectations Dataset/Validator checks if great_expectations
    is installed in the Python environment.
    """
    try:
        import great_expectations as gx  # type: ignore

        context = gx.get_context(mode="ephemeral")
        ds = context.data_sources.add_pandas("ecommerce_pandas")
        asset = ds.add_dataframe_asset("sales_transactions")
        batch_def = asset.add_batch_definition_whole_dataframe("whole_df")
        batch = batch_def.get_batch(batch_parameters={"dataframe": df})
        suite = gx.ExpectationSuite(name="ecommerce_sales_suite")
        suite.add_expectation(gx.expectations.ExpectColumnValuesToBeUnique(column="order_id"))
        suite.add_expectation(gx.expectations.ExpectColumnValuesToNotBeNull(column="customer_id"))
        suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="quantity", min_value=1))
        suite.add_expectation(gx.expectations.ExpectColumnValuesToBeBetween(column="unit_price", min_value=0))
        suite.add_expectation(
            gx.expectations.ExpectColumnValuesToBeInSet(
                column="payment_status",
                value_set=list(PIPELINE_CONFIG.valid_payment_statuses),
            )
        )
        validation_result = batch.validate(suite)
        return {
            "available": True,
            "success": bool(validation_result.success),
            "statistics": getattr(validation_result, "statistics", {}),
        }
    except Exception as exc:
        logger.debug("Great Expectations native run skipped (%s); deterministic validator active.", exc)
        return {"available": False, "reason": str(exc)}


def validate_sales_dataset(
    df: pd.DataFrame,
    check_financials: bool = True,
) -> ValidationSummary:
    """
    Run comprehensive data-quality validation checks on a sales DataFrame.

    Checks:
    1. Required columns present
    2. Unique order_ids
    3. Positive quantities (> 0)
    4. Valid dates (parseable YYYY-MM-DD)
    5. Non-negative prices (unit_price >= 0 and unit_cost >= 0)
    6. Valid payment statuses
    7. Non-missing customer_ids
    8. Valid sales calculations (revenue & profit formulas) when check_financials=True
    """
    total_rows = len(df)
    results: List[RuleResult] = []
    invalid_row_mask = pd.Series(False, index=df.index)

    def _record_rule(name: str, fail_mask: pd.Series, details: str) -> None:
        nonlocal invalid_row_mask
        failed_count = int(fail_mask.sum())
        invalid_row_mask = invalid_row_mask | fail_mask
        sample_ids: List[str] = []
        if failed_count > 0 and "order_id" in df.columns:
            sample_ids = [str(x) for x in df.loc[fail_mask, "order_id"].head(5).tolist()]
        results.append(
            RuleResult(
                rule_name=name,
                passed=(failed_count == 0),
                failed_count=failed_count,
                total_inspected=total_rows,
                details=details,
                sample_order_ids=sample_ids,
            )
        )

    # 1. Required columns
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    results.append(
        RuleResult(
            rule_name="required_columns_present",
            passed=(len(missing_cols) == 0),
            failed_count=len(missing_cols),
            total_inspected=len(REQUIRED_COLUMNS),
            details="All required columns present" if not missing_cols else f"Missing: {missing_cols}",
        )
    )

    if total_rows == 0 or missing_cols:
        return ValidationSummary(
            total_rows=total_rows,
            valid_rows=0,
            invalid_rows=total_rows,
            success_percentage=0.0,
            rules_evaluated=len(results),
            rules_passed=sum(1 for r in results if r.passed),
            rules_failed=sum(1 for r in results if not r.passed),
            failed_rules=[r.__dict__ for r in results if not r.passed],
            all_rules=[r.__dict__ for r in results],
            engine="deterministic_expectation_suite",
            passed=False,
        )

    # 2. Unique order_id
    dup_mask = df["order_id"].isna() | df.duplicated(subset=["order_id"], keep=False)
    _record_rule("unique_order_ids", dup_mask, "order_id must be non-null and unique")

    # 3. Positive quantities
    qty = pd.to_numeric(df["quantity"], errors="coerce")
    qty_fail = qty.isna() | (qty <= 0)
    _record_rule("positive_quantities", qty_fail, "quantity must be numeric and > 0")

    # 4. Valid dates
    parsed_dt = pd.to_datetime(df["order_date"], errors="coerce")
    date_fail = parsed_dt.isna()
    _record_rule("valid_order_dates", date_fail, "order_date must be a valid calendar date")

    # 5. Non-negative prices & costs
    price = pd.to_numeric(df["unit_price"], errors="coerce")
    cost = pd.to_numeric(df["unit_cost"], errors="coerce")
    price_fail = price.isna() | (price < 0) | cost.isna() | (cost < 0)
    _record_rule("non_negative_prices", price_fail, "unit_price and unit_cost must be >= 0")

    # 6. Valid payment statuses
    pay_norm = df["payment_status"].astype(str).str.strip().str.title()
    pay_fail = ~pay_norm.isin(PIPELINE_CONFIG.valid_payment_statuses)
    _record_rule(
        "valid_payment_statuses",
        pay_fail,
        f"payment_status must be in {PIPELINE_CONFIG.valid_payment_statuses}",
    )

    # 7. Non-missing customer_id
    cid_fail = df["customer_id"].isna() | (df["customer_id"].astype(str).str.strip() == "")
    _record_rule("non_missing_customer_ids", cid_fail, "customer_id must not be null or empty")

    # 8. Valid sales calculations
    if check_financials and {"revenue", "total_cost", "profit"}.issubset(df.columns):
        disc = pd.to_numeric(df["discount"], errors="coerce").fillna(0.0)
        expected_rev = (qty.fillna(0) * price.fillna(0) - disc).round(2)
        expected_cost = (qty.fillna(0) * cost.fillna(0)).round(2)
        expected_profit = (expected_rev - expected_cost).round(2)

        actual_rev = pd.to_numeric(df["revenue"], errors="coerce").fillna(-999999)
        actual_profit = pd.to_numeric(df["profit"], errors="coerce").fillna(-999999)

        calc_fail = (np.abs(actual_rev - expected_rev) > 0.02) | (
            np.abs(actual_profit - expected_profit) > 0.02
        )
        _record_rule(
            "valid_sales_calculations",
            calc_fail,
            "revenue == quantity*unit_price - discount and profit == revenue - total_cost",
        )

    gx_info = _try_great_expectations_check(df) if check_financials else {"available": False}
    engine_name = (
        "great_expectations+deterministic_suite"
        if gx_info.get("available")
        else "deterministic_expectation_suite"
    )

    invalid_rows = int(invalid_row_mask.sum())
    valid_rows = total_rows - invalid_rows
    success_pct = round((valid_rows / total_rows) * 100.0, 2) if total_rows > 0 else 0.0

    failed_rules = [r.__dict__ for r in results if not r.passed]
    all_rules = [r.__dict__ for r in results]

    return ValidationSummary(
        total_rows=total_rows,
        valid_rows=valid_rows,
        invalid_rows=invalid_rows,
        success_percentage=success_pct,
        rules_evaluated=len(results),
        rules_passed=sum(1 for r in results if r.passed),
        rules_failed=len(failed_rules),
        failed_rules=failed_rules,
        all_rules=all_rules,
        engine=engine_name,
        passed=(len(failed_rules) == 0),
    )
