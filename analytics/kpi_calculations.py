"""
KPI Calculations & SQL Analytics Runner.

Executes the curated SQL analytical suite against SQLite, persists summary
KPI reports, and provides Python KPI calculation helpers used by the dashboard
and AI Business Analyst.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from config import PATHS
from database.sqlite_manager import SQLiteManager

logger = logging.getLogger(__name__)


def run_all_sql_analytics(
    db_path: Optional[Path] = None,
    save_report: bool = True,
) -> Dict[str, pd.DataFrame]:
    """Execute every .sql file in `analytics/sql/` against SQLite."""
    db = SQLiteManager(db_path=db_path)
    results: Dict[str, pd.DataFrame] = {}

    sql_files = sorted(PATHS.sql_dir.glob("*.sql"))
    for sql_file in sql_files:
        query = sql_file.read_text(encoding="utf-8")
        df = db.query_df(query)
        results[sql_file.stem] = df
        logger.debug("Executed %s -> %d rows", sql_file.name, len(df))

    if save_report and results:
        PATHS.ensure_directories()
        report_payload = {
            name: frame.to_dict(orient="records") for name, frame in results.items()
        }
        report_file = PATHS.processed_dir / "sql_kpi_report.json"
        report_file.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")
        logger.info("Saved SQL KPI report to %s", report_file)

    return results


def compute_executive_kpis(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute top-level executive KPIs from a filtered sales transactions DataFrame."""
    if df.empty:
        return {
            "total_revenue": 0.0,
            "total_profit": 0.0,
            "total_cost": 0.0,
            "total_orders": 0,
            "total_customers": 0,
            "total_units": 0,
            "avg_order_value": 0.0,
            "profit_margin_pct": 0.0,
            "total_discount": 0.0,
        }

    total_revenue = round(float(df["revenue"].sum()), 2)
    total_profit = round(float(df["profit"].sum()), 2)
    total_cost = round(float(df["total_cost"].sum()), 2)
    total_orders = int(df["order_id"].nunique())
    total_customers = int(df["customer_id"].nunique())
    total_units = int(df["quantity"].sum())
    avg_order_value = round(total_revenue / total_orders, 2) if total_orders > 0 else 0.0
    profit_margin_pct = round((total_profit / total_revenue) * 100.0, 2) if total_revenue > 0 else 0.0
    total_discount = round(float(df["discount"].sum()), 2)

    return {
        "total_revenue": total_revenue,
        "total_profit": total_profit,
        "total_cost": total_cost,
        "total_orders": total_orders,
        "total_customers": total_customers,
        "total_units": total_units,
        "avg_order_value": avg_order_value,
        "profit_margin_pct": profit_margin_pct,
        "total_discount": total_discount,
    }


def compute_yoy_comparison(df: pd.DataFrame) -> pd.DataFrame:
    """Compute Year-over-Year monthly revenue and profit comparison when >=2 years exist."""
    if df.empty or "order_year" not in df.columns or df["order_year"].nunique() < 2:
        return pd.DataFrame()

    monthly = (
        df.groupby(["order_year", "order_month"], as_index=False)
        .agg(revenue=("revenue", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"))
        .sort_values(["order_month", "order_year"])
    )
    return monthly
