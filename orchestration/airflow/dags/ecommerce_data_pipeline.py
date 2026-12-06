"""
Apache Airflow DAG: ecommerce_data_pipeline

Orchestrates the end-to-end Enterprise E-Commerce Data Intelligence Pipeline
with modular task boundaries, retries, failure logging, XCom path handoffs,
and concurrency guards to prevent duplicate processing.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path
import sys

# Ensure project root is importable inside Airflow workers
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from airflow import DAG
from airflow.operators.python import PythonOperator

logger = logging.getLogger("airflow.task.ecommerce_data_pipeline")


def _on_failure_callback(context: dict) -> None:
    task_instance = context.get("task_instance")
    dag_id = context.get("dag").dag_id if context.get("dag") else "ecommerce_data_pipeline"
    logger.error(
        "Airflow task failed | dag=%s task=%s execution_date=%s exception=%s",
        dag_id,
        getattr(task_instance, "task_id", "unknown"),
        context.get("execution_date"),
        context.get("exception"),
    )


def task_extract_sales_data(**context) -> str:
    from config import PATHS
    from ingestion.csv_extractor import extract_from_csv
    from ingestion.data_generator import generate_synthetic_ecommerce_dataset

    PATHS.ensure_directories()
    raw_csv = PATHS.raw_dir / "raw_ecommerce_sales.csv"
    if not raw_csv.exists():
        generate_synthetic_ecommerce_dataset(num_records=1200, save_to_disk=True)

    result = extract_from_csv(raw_csv, archive_raw=True)
    logger.info("Extracted %d raw rows (sha256=%s)", result.row_count, result.sha256[:12])
    return result.source_path


def task_validate_raw_data(**context) -> dict:
    import pandas as pd
    from quality.validation import validate_sales_dataset

    ti = context["ti"]
    raw_path = ti.xcom_pull(task_ids="extract_sales_data")
    raw_df = pd.read_csv(raw_path, dtype=str)
    summary = validate_sales_dataset(raw_df, check_financials=False)
    logger.info(
        "Raw validation baseline: valid=%d/%d (%.2f%%)",
        summary.valid_rows,
        summary.total_rows,
        summary.success_percentage,
    )
    return {
        "total_rows": summary.total_rows,
        "valid_rows": summary.valid_rows,
        "invalid_rows": summary.invalid_rows,
        "success_percentage": summary.success_percentage,
    }


def task_clean_sales_data(**context) -> dict:
    import pandas as pd
    from config import PATHS
    from processing.cleaning import clean_sales_data

    ti = context["ti"]
    raw_path = ti.xcom_pull(task_ids="extract_sales_data")
    raw_df = pd.read_csv(raw_path, dtype=str)
    cust_path = PATHS.sample_dir / "customers.csv"
    customers_ref = pd.read_csv(cust_path) if cust_path.exists() else None

    result = clean_sales_data(raw_df, customers_lookup=customers_ref)
    cleaned_stage = PATHS.processed_dir / "airflow_stage_cleaned.csv"
    rejected_stage = PATHS.processed_dir / "rejected_ecommerce_sales.csv"
    result.cleaned_df.to_csv(cleaned_stage, index=False)
    result.rejected_df.to_csv(rejected_stage, index=False)

    return {
        "cleaned_path": str(cleaned_stage),
        "rejected_path": str(rejected_stage),
        "metrics": result.metrics,
    }


def task_transform_sales_data(**context) -> str:
    import pandas as pd
    from config import PATHS
    from processing.transformations import transform_sales_data

    ti = context["ti"]
    clean_info = ti.xcom_pull(task_ids="clean_sales_data")
    cleaned_df = pd.read_csv(clean_info["cleaned_path"])
    transformed = transform_sales_data(cleaned_df)

    transformed_stage = PATHS.processed_dir / "cleaned_ecommerce_sales.csv"
    transformed.sales_transactions.to_csv(transformed_stage, index=False)
    return str(transformed_stage)


def task_load_to_database(**context) -> dict:
    import pandas as pd
    from config import PATHS
    from database.sqlite_manager import SQLiteManager
    from processing.transformations import transform_sales_data

    ti = context["ti"]
    clean_info = ti.xcom_pull(task_ids="clean_sales_data")
    cleaned_df = pd.read_csv(clean_info["cleaned_path"])
    cust_path = PATHS.sample_dir / "customers.csv"
    prod_path = PATHS.sample_dir / "products.csv"
    reg_path = PATHS.sample_dir / "regions.csv"

    transformed = transform_sales_data(
        cleaned_df,
        customers_ref=pd.read_csv(cust_path) if cust_path.exists() else None,
        products_ref=pd.read_csv(prod_path) if prod_path.exists() else None,
        regions_ref=pd.read_csv(reg_path) if reg_path.exists() else None,
    )
    db = SQLiteManager()
    counts = db.load_transformed_dataset(transformed, incremental=False)
    logger.info("Database loaded: %s", counts)
    return counts


def task_run_quality_checks(**context) -> dict:
    import pandas as pd
    from config import PATHS
    from database.sqlite_manager import SQLiteManager
    from quality.quality_report import save_quality_report
    from quality.validation import validate_sales_dataset

    ti = context["ti"]
    raw_path = ti.xcom_pull(task_ids="extract_sales_data")
    clean_info = ti.xcom_pull(task_ids="clean_sales_data")
    raw_df = pd.read_csv(raw_path, dtype=str)

    db = SQLiteManager()
    loaded_df = db.query_df("SELECT * FROM sales_transactions;")
    raw_summary = validate_sales_dataset(raw_df, check_financials=False)
    post_summary = validate_sales_dataset(loaded_df, check_financials=True)
    save_quality_report(raw_summary, post_summary, clean_info["metrics"])

    if not post_summary.passed:
        raise ValueError(f"Post-ETL data quality gate failed: {post_summary.failed_rules}")
    return {"quality_score": post_summary.success_percentage, "passed": post_summary.passed}


def task_generate_analytics(**context) -> dict:
    from analytics.kpi_calculations import run_all_sql_analytics

    results = run_all_sql_analytics(save_report=True)
    return {name: len(df) for name, df in results.items()}


def task_export_dashboard_data(**context) -> dict:
    import pandas as pd
    from config import PATHS
    from etl_pipeline import export_bi_datasets
    from processing.transformations import transform_sales_data

    ti = context["ti"]
    clean_info = ti.xcom_pull(task_ids="clean_sales_data")
    cleaned_df = pd.read_csv(clean_info["cleaned_path"])
    transformed = transform_sales_data(cleaned_df)
    exports = export_bi_datasets(
        sales_transactions=transformed.sales_transactions,
        customers=transformed.customers,
        products=transformed.products,
        regions=transformed.regions,
        dim_dates=transformed.dim_dates,
        order_items=transformed.order_items,
        orders=transformed.orders,
    )
    logger.info("Exported BI artifacts: %s", exports)
    return exports


default_args = {
    "owner": "data-engineering",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "on_failure_callback": _on_failure_callback,
}

with DAG(
    dag_id="ecommerce_data_pipeline",
    default_args=default_args,
    description="Enterprise E-Commerce ETL, Quality Validation, Analytics & BI Export DAG",
    schedule="@daily",
    start_date=datetime(2025, 1, 1),
    catchup=False,
    max_active_runs=1,
    tags=["ecommerce", "etl", "analytics", "data-quality"],
) as dag:
    extract_sales_data = PythonOperator(
        task_id="extract_sales_data",
        python_callable=task_extract_sales_data,
    )

    validate_raw_data = PythonOperator(
        task_id="validate_raw_data",
        python_callable=task_validate_raw_data,
    )

    clean_sales_data = PythonOperator(
        task_id="clean_sales_data",
        python_callable=task_clean_sales_data,
    )

    transform_sales_data = PythonOperator(
        task_id="transform_sales_data",
        python_callable=task_transform_sales_data,
    )

    load_to_database = PythonOperator(
        task_id="load_to_database",
        python_callable=task_load_to_database,
    )

    run_quality_checks = PythonOperator(
        task_id="run_quality_checks",
        python_callable=task_run_quality_checks,
    )

    generate_analytics = PythonOperator(
        task_id="generate_analytics",
        python_callable=task_generate_analytics,
    )

    export_dashboard_data = PythonOperator(
        task_id="export_dashboard_data",
        python_callable=task_export_dashboard_data,
    )

    (
        extract_sales_data
        >> validate_raw_data
        >> clean_sales_data
        >> transform_sales_data
        >> load_to_database
        >> run_quality_checks
        >> generate_analytics
        >> export_dashboard_data
    )
