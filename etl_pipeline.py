"""
End-to-End E-Commerce ETL Pipeline.

Independently executable Python pipeline (also invoked by the Apache Airflow DAG)
that performs:
1. Extract: CSV / REST API / Synthetic dataset generation (preserving raw files)
2. Pre-Clean Inspection: Data quality baseline on raw records
3. Transform: Cleaning, deduplication, standardization, financial calculations,
   and relational / star-schema modeling
4. Load: Transactional SQLite loading + quarantine of rejected rows
5. Post-Load Quality Validation: Expectation suite & JSON/Markdown reports
6. Analytics & BI Export: Power BI star-schema CSVs, Tableau analytical exports,
   and SQL KPI report execution
"""

from __future__ import annotations

import argparse
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd

from config import PATHS
from database.sqlite_manager import SQLiteManager
from ingestion.api_extractor import extract_products_from_api
from ingestion.cloud_storage import S3StorageAdapter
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

logger = logging.getLogger(__name__)


def export_bi_datasets(
    sales_transactions: pd.DataFrame,
    customers: pd.DataFrame,
    products: pd.DataFrame,
    regions: pd.DataFrame,
    dim_dates: pd.DataFrame,
    order_items: pd.DataFrame,
    orders: pd.DataFrame,
) -> Dict[str, str]:
    """Export cleaned datasets for Power BI star-schema and Tableau analytics."""
    PATHS.ensure_directories()

    # Processed layer
    processed_sales_path = PATHS.processed_dir / "cleaned_ecommerce_sales.csv"
    sales_transactions.to_csv(processed_sales_path, index=False)

    # Power BI star-schema exports
    fact_sales = order_items.merge(
        orders[["order_id", "order_date", "customer_id", "region_id", "sales_channel", "payment_status", "shipping_status"]],
        on="order_id",
        how="left",
    ).rename(columns={"order_date": "date_key"})

    pbi_files = {
        "fact_sales": PATHS.powerbi_dir / "fact_sales.csv",
        "dim_customers": PATHS.powerbi_dir / "dim_customers.csv",
        "dim_products": PATHS.powerbi_dir / "dim_products.csv",
        "dim_regions": PATHS.powerbi_dir / "dim_regions.csv",
        "dim_dates": PATHS.powerbi_dir / "dim_dates.csv",
    }
    fact_sales.to_csv(pbi_files["fact_sales"], index=False)
    customers.to_csv(pbi_files["dim_customers"], index=False)
    products.to_csv(pbi_files["dim_products"], index=False)
    regions.to_csv(pbi_files["dim_regions"], index=False)
    dim_dates.to_csv(pbi_files["dim_dates"], index=False)

    # Tableau-compatible analytical flat exports
    tableau_flat = PATHS.tableau_dir / "tableau_ecommerce_analytics.csv"
    sales_transactions.to_csv(tableau_flat, index=False)

    monthly_kpis = (
        sales_transactions.groupby(["year_month", "region", "category", "sales_channel"], as_index=False)
        .agg(
            orders_count=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            total_revenue=("revenue", "sum"),
            total_cost=("total_cost", "sum"),
            total_profit=("profit", "sum"),
            total_discount=("discount", "sum"),
        )
    )
    monthly_kpis["profit_margin_pct"] = (
        (monthly_kpis["total_profit"] / monthly_kpis["total_revenue"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0).round(2)
    tableau_monthly = PATHS.tableau_dir / "tableau_monthly_kpis.csv"
    monthly_kpis.to_csv(tableau_monthly, index=False)

    return {
        "processed_sales": str(processed_sales_path),
        "powerbi_fact_sales": str(pbi_files["fact_sales"]),
        "tableau_analytics": str(tableau_flat),
        "tableau_monthly_kpis": str(tableau_monthly),
    }


def run_etl_pipeline(
    source_csv: Optional[Path] = None,
    generate_if_missing: bool = True,
    num_synthetic_records: int = 1200,
    incremental: bool = False,
    fetch_api: bool = False,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Execute the complete ETL pipeline and return a structured execution summary.
    """
    PATHS.ensure_directories()
    run_id = f"RUN-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:6]}"
    started_at = datetime.now(timezone.utc).isoformat()
    t0 = time.perf_counter()

    db_manager = SQLiteManager(db_path=db_path)

    try:
        # Step 1: Extract
        target_csv = Path(source_csv) if source_csv else PATHS.raw_dir / "raw_ecommerce_sales.csv"
        if not target_csv.exists():
            if generate_if_missing:
                logger.info("Raw CSV not found; generating synthetic dataset (%d records)...", num_synthetic_records)
                generate_synthetic_ecommerce_dataset(num_records=num_synthetic_records, save_to_disk=True)
            else:
                raise FileNotFoundError(f"Input CSV does not exist: {target_csv}")

        extraction = extract_from_csv(target_csv, archive_raw=True)
        raw_df = extraction.dataframe

        # Optional REST API enrichment / extraction check
        api_info = {"status": "skipped"}
        if fetch_api:
            api_info = extract_products_from_api(allow_fallback=True)
            api_info = {k: v for k, v in api_info.items() if k != "dataframe"}

        # Optional AWS S3 raw lake sync (skips cleanly if unconfigured)
        s3_status = S3StorageAdapter().upload_file(target_csv, f"raw/{target_csv.name}")

        # Load reference dimensions if present
        cust_path = PATHS.sample_dir / "customers.csv"
        prod_path = PATHS.sample_dir / "products.csv"
        reg_path = PATHS.sample_dir / "regions.csv"

        customers_ref = pd.read_csv(cust_path) if cust_path.exists() else generate_customers_dimension()
        products_ref = pd.read_csv(prod_path) if prod_path.exists() else generate_products_dimension()
        regions_ref = pd.read_csv(reg_path) if reg_path.exists() else generate_regions_dimension()

        # Step 2: Raw pre-cleaning data quality baseline
        raw_quality = validate_sales_dataset(raw_df, check_financials=False)

        # Step 3: Clean & Deduplicate
        cleaning_result = clean_sales_data(raw_df, customers_lookup=customers_ref)

        # Step 4: Transform & Calculate Business Metrics
        transformed = transform_sales_data(
            cleaning_result.cleaned_df,
            customers_ref=customers_ref,
            products_ref=products_ref,
            regions_ref=regions_ref,
        )

        # Step 5: Post-ETL Validation Gate
        post_quality = validate_sales_dataset(transformed.sales_transactions, check_financials=True)
        report_paths = save_quality_report(raw_quality, post_quality, cleaning_result.metrics)

        # Step 6: Load to SQLite & Quarantine Rejected Rows
        table_counts = db_manager.load_transformed_dataset(transformed, incremental=incremental)
        quarantined_count = db_manager.save_rejected_records(run_id, cleaning_result.rejected_df)

        # Also persist rejected CSV for easy inspection
        rejected_csv_path = PATHS.processed_dir / "rejected_ecommerce_sales.csv"
        cleaning_result.rejected_df.to_csv(rejected_csv_path, index=False)

        # Step 7: Export BI datasets (Power BI & Tableau)
        export_paths = export_bi_datasets(
            sales_transactions=transformed.sales_transactions,
            customers=transformed.customers,
            products=transformed.products,
            regions=transformed.regions,
            dim_dates=transformed.dim_dates,
            order_items=transformed.order_items,
            orders=transformed.orders,
        )

        duration = round(time.perf_counter() - t0, 3)
        completed_at = datetime.now(timezone.utc).isoformat()
        final_status = "SUCCESS" if post_quality.passed else "COMPLETED_WITH_WARNINGS"

        summary: Dict[str, Any] = {
            "run_id": run_id,
            "started_at": started_at,
            "completed_at": completed_at,
            "duration_seconds": duration,
            "source_records": int(cleaning_result.metrics["source_records"]),
            "processed_records": int(cleaning_result.metrics["cleaned_records"]),
            "rejected_records": int(cleaning_result.metrics["rejected_records"]),
            "duplicate_records": int(cleaning_result.metrics["duplicate_records"]),
            "quarantined_in_db": quarantined_count,
            "recovered_customer_names": int(cleaning_result.metrics["recovered_customer_names"]),
            "standardized_categories": int(cleaning_result.metrics["standardized_categories"]),
            "rejection_breakdown": cleaning_result.metrics["rejection_breakdown"],
            "quality_score": post_quality.success_percentage,
            "quality_failures": post_quality.rules_failed,
            "raw_quality_score": raw_quality.success_percentage,
            "table_counts": table_counts,
            "quality_reports": {k: str(v) for k, v in report_paths.items()},
            "exports": export_paths,
            "api_extraction": api_info,
            "s3_sync": s3_status,
            "status": final_status,
            "notes": f"Loaded {table_counts.get('sales_transactions', 0)} records into SQLite.",
        }

        db_manager.log_pipeline_run(summary)

        summary_path = PATHS.processed_dir / "latest_pipeline_summary.json"
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

        logger.info(
            "Pipeline %s finished in %.2fs: source=%d processed=%d rejected=%d duplicates=%d quality=%.2f%%",
            run_id,
            duration,
            summary["source_records"],
            summary["processed_records"],
            summary["rejected_records"],
            summary["duplicate_records"],
            summary["quality_score"],
        )
        return summary

    except Exception as exc:
        duration = round(time.perf_counter() - t0, 3)
        completed_at = datetime.now(timezone.utc).isoformat()
        logger.exception("ETL pipeline failed: %s", exc)
        fail_summary = {
            "run_id": run_id,
            "started_at": started_at,
            "completed_at": completed_at,
            "duration_seconds": duration,
            "source_records": 0,
            "processed_records": 0,
            "rejected_records": 0,
            "duplicate_records": 0,
            "quality_score": 0.0,
            "quality_failures": 1,
            "status": "FAILED",
            "notes": str(exc),
        }
        try:
            db_manager.log_pipeline_run(fail_summary)
        except Exception:
            pass
        raise


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    )
    parser = argparse.ArgumentParser(description="Run Enterprise E-Commerce ETL Pipeline")
    parser.add_argument("--source-csv", type=str, default=None, help="Optional path to raw CSV")
    parser.add_argument("--records", type=int, default=1200, help="Synthetic records count if generating")
    parser.add_argument("--incremental", action="store_true", help="Enable incremental upsert mode")
    parser.add_argument("--fetch-api", action="store_true", help="Also fetch REST API product feed")
    args = parser.parse_args()

    result = run_etl_pipeline(
        source_csv=Path(args.source_csv) if args.source_csv else None,
        num_synthetic_records=args.records,
        incremental=args.incremental,
        fetch_api=args.fetch_api,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
