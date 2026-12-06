"""
Snowflake Data Warehouse Loader.

Executes DDL initialization and loads Pandas DataFrames into ECOMMERCE_DB
tables (`DIM_CUSTOMER`, `DIM_PRODUCT`, `DIM_REGION`, `DIM_DATE`, `FACT_SALES`).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from config import SNOWFLAKE_CONFIG
from database.sqlite_manager import SQLiteManager
from warehouse.snowflake.connection import get_snowflake_status, snowflake_connection

logger = logging.getLogger(__name__)

SNOWFLAKE_DDL_PATH = Path(__file__).resolve().parent / "schema.sql"


def initialize_snowflake_warehouse() -> Dict[str, Any]:
    """Execute Snowflake DDL statements when credentials and connector are present."""
    status = get_snowflake_status()
    if status["status"] != "ready":
        return status

    ddl = SNOWFLAKE_DDL_PATH.read_text(encoding="utf-8")
    statements = [stmt.strip() for stmt in ddl.split(";") if stmt.strip()]

    with snowflake_connection() as conn:
        cursor = conn.cursor()
        try:
            for stmt in statements:
                cursor.execute(stmt)
        finally:
            cursor.close()

    return {
        "status": "initialized",
        "database": SNOWFLAKE_CONFIG.database,
        "statements_executed": len(statements),
    }


def load_dataframe_to_snowflake(
    df: pd.DataFrame,
    table_name: str,
    schema_name: str = "ANALYTICS",
) -> Dict[str, Any]:
    """Upload a DataFrame into a target Snowflake table using write_pandas."""
    status = get_snowflake_status()
    if status["status"] != "ready":
        return status

    from snowflake.connector.pandas_tools import write_pandas  # type: ignore

    upload_df = df.copy()
    upload_df.columns = [str(c).upper() for c in upload_df.columns]

    with snowflake_connection() as conn:
        success, nchunks, nrows, _ = write_pandas(
            conn=conn,
            df=upload_df,
            table_name=table_name.upper(),
            database=SNOWFLAKE_CONFIG.database,
            schema=schema_name.upper(),
            auto_create_table=False,
        )
    return {
        "status": "loaded" if success else "failed",
        "table": f"{SNOWFLAKE_CONFIG.database}.{schema_name.upper()}.{table_name.upper()}",
        "chunks": nchunks,
        "rows_loaded": nrows,
    }


def sync_sqlite_to_snowflake() -> Dict[str, Any]:
    """Sync curated SQLite tables into Snowflake ANALYTICS star schema."""
    status = get_snowflake_status()
    if status["status"] != "ready":
        return status

    init_res = initialize_snowflake_warehouse()
    db = SQLiteManager()
    mapping = {
        "DIM_CUSTOMER": db.query_df("SELECT customer_id, customer_name, email, segment, region, signup_date FROM customers"),
        "DIM_PRODUCT": db.query_df("SELECT product_id, product_name, category, unit_price, unit_cost FROM products"),
        "DIM_REGION": db.query_df("SELECT region_id, region, country, market_tier FROM regions"),
        "DIM_DATE": db.query_df("SELECT date_key, year, quarter, month, month_name, year_month, day, day_of_week, is_weekend FROM dim_dates"),
        "FACT_SALES": db.query_df(
            """
            SELECT order_id, order_date AS date_key, customer_id, product_id, region_id,
                   sales_channel, payment_status, shipping_status, quantity, unit_price,
                   unit_cost, discount, gross_amount, revenue, total_cost, profit, profit_margin
            FROM sales_transactions
            """
        ),
    }

    results = {}
    for target_tbl, frame in mapping.items():
        results[target_tbl] = load_dataframe_to_snowflake(frame, target_tbl, schema_name="ANALYTICS")

    return {"init": init_res, "loads": results}
