"""
Native Local Workflow Orchestrator (No Docker Required).

Executes the exact 8 stages of the `ecommerce_data_pipeline` Airflow DAG
directly in Python on Windows/macOS/Linux with per-task retry logic,
timing telemetry, and failure handling.

Usage:
    python orchestrate_local.py
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Tuple

import pandas as pd

from analytics.kpi_calculations import run_all_sql_analytics
from config import PATHS
from database.sqlite_manager import SQLiteManager
from etl_pipeline import export_bi_datasets
from ingestion.csv_extractor import extract_from_csv
from ingestion.data_generator import (
    generate_customers_dimension,
    generate_products_dimension,
    generate_regions_dimension,
    generate_synthetic_ecommerce_dataset,
)
from processing.cleaning import clean_sales_data
from processing.transformations import transform_sales_data
from quality.quality_report import save_quality_report
from quality.validation import validate_sales_dataset

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("local_orchestrator")


def _run_with_retries(
    task_name: str,
    fn: Callable[..., Any],
    *args: Any,
    retries: int = 2,
    delay_seconds: float = 1.0,
    **kwargs: Any,
) -> Any:
    """Execute a pipeline task with automatic retry handling."""
    attempt = 0
    while True:
        attempt += 1
        t0 = time.perf_counter()
        try:
            logger.info("[TASK START] %s (attempt %d/%d)", task_name, attempt, retries + 1)
            result = fn(*args, **kwargs)
            logger.info("[TASK DONE]  %s in %.2fs", task_name, time.perf_counter() - t0)
            return result
        except Exception as exc:
            logger.warning("[TASK ERROR] %s failed on attempt %d: %s", task_name, attempt, exc)
            if attempt > retries:
                logger.error("[TASK FAIL]  %s exhausted retries", task_name)
                raise
            time.sleep(delay_seconds)


def run_local_dag(retries: int = 2) -> Dict[str, Any]:
    """Run all 8 orchestrated pipeline stages natively without Docker or Airflow."""
    PATHS.ensure_directories()
    run_id = f"LOCAL-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:6]}"
    started_at = datetime.now(timezone.utc).isoformat()
    t_start = time.perf_counter()
    state: Dict[str, Any] = {}

    def step_extract_sales_data() -> None:
        raw_csv = PATHS.raw_dir / "raw_ecommerce_sales.csv"
        if not raw_csv.exists():
            generate_synthetic_ecommerce_dataset(num_records=1200, save_to_disk=True)
        extraction = extract_from_csv(raw_csv, archive_raw=True)
        state["raw_df"] = extraction.dataframe

    def step_validate_raw_data() -> None:
        state["raw_quality"] = validate_sales_dataset(state["raw_df"], check_financials=False)

    def step_clean_sales_data() -> None:
        cust_path = PATHS.sample_dir / "customers.csv"
        cust_ref = pd.read_csv(cust_path) if cust_path.exists() else generate_customers_dimension()
        state["customers_ref"] = cust_ref
        state["cleaning_result"] = clean_sales_data(state["raw_df"], customers_lookup=cust_ref)

    def step_transform_sales_data() -> None:
        prod_path = PATHS.sample_dir / "products.csv"
        reg_path = PATHS.sample_dir / "regions.csv"
        prod_ref = pd.read_csv(prod_path) if prod_path.exists() else generate_products_dimension()
        reg_ref = pd.read_csv(reg_path) if reg_path.exists() else generate_regions_dimension()
        state["transformed"] = transform_sales_data(
            state["cleaning_result"].cleaned_df,
            customers_ref=state["customers_ref"],
            products_ref=prod_ref,
            regions_ref=reg_ref,
        )

    def step_load_to_database() -> None:
        db = SQLiteManager()
        state["table_counts"] = db.load_transformed_dataset(state["transformed"], incremental=False)
        state["quarantined"] = db.save_rejected_records(run_id, state["cleaning_result"].rejected_df)

    def step_run_quality_checks() -> None:
        db = SQLiteManager()
        loaded_df = db.query_df("SELECT * FROM sales_transactions;")
        post_q = validate_sales_dataset(loaded_df, check_financials=True)
        state["post_quality"] = post_q
        state["quality_reports"] = save_quality_report(
            state["raw_quality"],
            post_q,
            state["cleaning_result"].metrics,
        )
        if not post_q.passed:
            raise ValueError(f"Post-ETL quality gate failed: {post_q.failed_rules}")

    def step_generate_analytics() -> None:
        sql_results = run_all_sql_analytics(save_report=True)
        state["sql_queries_count"] = len(sql_results)

    def step_export_dashboard_data() -> None:
        t = state["transformed"]
        state["exports"] = export_bi_datasets(
            sales_transactions=t.sales_transactions,
            customers=t.customers,
            products=t.products,
            regions=t.regions,
            dim_dates=t.dim_dates,
            order_items=t.order_items,
            orders=t.orders,
        )

    tasks: List[Tuple[str, Callable[[], None]]] = [
        ("extract_sales_data", step_extract_sales_data),
        ("validate_raw_data", step_validate_raw_data),
        ("clean_sales_data", step_clean_sales_data),
        ("transform_sales_data", step_transform_sales_data),
        ("load_to_database", step_load_to_database),
        ("run_quality_checks", step_run_quality_checks),
        ("generate_analytics", step_generate_analytics),
        ("export_dashboard_data", step_export_dashboard_data),
    ]

    for task_name, task_fn in tasks:
        _run_with_retries(task_name, task_fn, retries=retries)

    duration = round(time.perf_counter() - t_start, 3)
    completed_at = datetime.now(timezone.utc).isoformat()
    metrics = state["cleaning_result"].metrics
    post_q = state["post_quality"]

    summary = {
        "run_id": run_id,
        "orchestrator": "native_python_local",
        "started_at": started_at,
        "completed_at": completed_at,
        "duration_seconds": duration,
        "source_records": int(metrics["source_records"]),
        "processed_records": int(metrics["cleaned_records"]),
        "rejected_records": int(metrics["rejected_records"]),
        "duplicate_records": int(metrics["duplicate_records"]),
        "quality_score": post_q.success_percentage,
        "quality_failures": post_q.rules_failed,
        "sql_queries_executed": state["sql_queries_count"],
        "table_counts": state["table_counts"],
        "status": "SUCCESS",
        "notes": "Executed all 8 DAG stages natively without Docker.",
    }
    SQLiteManager().log_pipeline_run(summary)
    return summary


if __name__ == "__main__":
    result = run_local_dag()
    print(json.dumps(result, indent=2))
