"""
SQLite Database Manager.

Manages transactional loading of cleaned and transformed datasets into the
operational SQLite database (`data/ecommerce.db`), enforces schema constraints,
records pipeline execution telemetry, and provides safe query helpers.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

import pandas as pd

from config import PATHS
from processing.transformations import TransformedDataset

logger = logging.getLogger(__name__)

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"


class SQLiteManager:
    """Zero-config relational database manager for local MVP execution."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path) if db_path else PATHS.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize_schema(self) -> None:
        """Create tables, constraints, views, and indexes from schema.sql."""
        ddl = SCHEMA_FILE.read_text(encoding="utf-8")
        with self.connection() as conn:
            conn.executescript(ddl)
        logger.info("Initialized SQLite schema at %s", self.db_path)

    def load_transformed_dataset(
        self,
        dataset: TransformedDataset,
        incremental: bool = False,
    ) -> Dict[str, int]:
        """
        Load dimension, order, and fact/transaction tables inside a single transaction.
        Supports full refresh (`incremental=False`) or upsert-style incremental loading.
        """
        self.initialize_schema()
        counts: Dict[str, int] = {}

        with self.connection() as conn:
            if not incremental:
                # Delete in foreign-key-safe reverse dependency order
                for tbl in (
                    "order_items",
                    "orders",
                    "sales_transactions",
                    "dim_dates",
                    "products",
                    "customers",
                    "regions",
                ):
                    conn.execute(f"DELETE FROM {tbl};")

                dataset.regions.to_sql("regions", conn, if_exists="append", index=False)
                dataset.customers.to_sql("customers", conn, if_exists="append", index=False)
                dataset.products.to_sql("products", conn, if_exists="append", index=False)
                dataset.dim_dates.to_sql("dim_dates", conn, if_exists="append", index=False)
                dataset.orders.to_sql("orders", conn, if_exists="append", index=False)
                dataset.order_items.to_sql("order_items", conn, if_exists="append", index=False)
                dataset.sales_transactions.to_sql(
                    "sales_transactions", conn, if_exists="append", index=False
                )
            else:
                # Incremental: upsert dimensions and append only unseen orders
                existing_orders = {
                    row[0] for row in conn.execute("SELECT order_id FROM orders").fetchall()
                }
                for tbl, df, pk in (
                    ("regions", dataset.regions, "region_id"),
                    ("customers", dataset.customers, "customer_id"),
                    ("products", dataset.products, "product_id"),
                    ("dim_dates", dataset.dim_dates, "date_key"),
                ):
                    existing_pks = {
                        row[0] for row in conn.execute(f"SELECT {pk} FROM {tbl}").fetchall()
                    }
                    new_rows = df[~df[pk].isin(existing_pks)]
                    if not new_rows.empty:
                        new_rows.to_sql(tbl, conn, if_exists="append", index=False)

                new_orders = dataset.orders[~dataset.orders["order_id"].isin(existing_orders)]
                new_items = dataset.order_items[
                    ~dataset.order_items["order_id"].isin(existing_orders)
                ]
                new_tx = dataset.sales_transactions[
                    ~dataset.sales_transactions["order_id"].isin(existing_orders)
                ]
                if not new_orders.empty:
                    new_orders.to_sql("orders", conn, if_exists="append", index=False)
                if not new_items.empty:
                    new_items.to_sql("order_items", conn, if_exists="append", index=False)
                if not new_tx.empty:
                    new_tx.to_sql("sales_transactions", conn, if_exists="append", index=False)

            for tbl in (
                "customers",
                "products",
                "regions",
                "dim_dates",
                "orders",
                "order_items",
                "sales_transactions",
            ):
                counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])

        logger.info("Loaded SQLite tables: %s", counts)
        return counts

    def save_rejected_records(self, run_id: str, rejected_df: pd.DataFrame) -> int:
        """Persist quarantined records for auditability."""
        if rejected_df.empty:
            return 0
        self.initialize_schema()
        now_iso = datetime.now(timezone.utc).isoformat()
        rows = []
        for _, row in rejected_df.iterrows():
            payload = row.drop(labels=["rejection_reason"], errors="ignore").to_dict()
            clean_payload = {k: (None if pd.isna(v) else str(v)) for k, v in payload.items()}
            rows.append(
                (
                    run_id,
                    None if pd.isna(row.get("order_id")) else str(row.get("order_id")),
                    str(row.get("rejection_reason", "unknown")),
                    json.dumps(clean_payload),
                    now_iso,
                )
            )
        with self.connection() as conn:
            conn.executemany(
                """
                INSERT INTO rejected_records (run_id, order_id, rejection_reason, raw_payload, rejected_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

    def log_pipeline_run(self, summary: Dict[str, Any]) -> None:
        """Insert a pipeline execution telemetry record."""
        self.initialize_schema()
        with self.connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO pipeline_runs (
                    run_id, started_at, completed_at, duration_seconds,
                    source_records, processed_records, rejected_records,
                    duplicate_records, quality_score, quality_failures, status, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    summary["run_id"],
                    summary["started_at"],
                    summary["completed_at"],
                    float(summary["duration_seconds"]),
                    int(summary["source_records"]),
                    int(summary["processed_records"]),
                    int(summary["rejected_records"]),
                    int(summary["duplicate_records"]),
                    float(summary["quality_score"]),
                    int(summary["quality_failures"]),
                    summary["status"],
                    summary.get("notes", ""),
                ),
            )

    def query_df(self, sql: str, params: tuple = ()) -> pd.DataFrame:
        """Execute a read-only SQL query and return a DataFrame."""
        if not self.db_path.exists():
            return pd.DataFrame()
        with self.connection() as conn:
            return pd.read_sql_query(sql, conn, params=params)
