"""
Optional PostgreSQL Database Adapter.

Provides an enterprise PostgreSQL connector implementing the same loading
contract as SQLiteManager. Requires `psycopg2-binary` and a running PostgreSQL
instance configured via environment variables.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

import pandas as pd

from config import DB_CONFIG

logger = logging.getLogger(__name__)


class PostgresManager:
    """Optional PostgreSQL operational database adapter."""

    def __init__(self) -> None:
        self.host = DB_CONFIG.postgres_host
        self.port = DB_CONFIG.postgres_port
        self.database = DB_CONFIG.postgres_db
        self.user = DB_CONFIG.postgres_user
        self.password = DB_CONFIG.postgres_password

    def is_configured(self) -> bool:
        return bool(self.host and self.database and self.user and self.password)

    def test_connection(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "status": "not_configured",
                "reason": "POSTGRES_PASSWORD not set in environment; SQLite MVP is active.",
            }
        try:
            import psycopg2  # type: ignore

            conn = psycopg2.connect(
                host=self.host,
                port=self.port,
                dbname=self.database,
                user=self.user,
                password=self.password,
                connect_timeout=5,
            )
            conn.close()
            return {"status": "connected", "host": self.host, "database": self.database}
        except ImportError:
            return {
                "status": "driver_missing",
                "reason": "Install psycopg2-binary to enable PostgreSQL connectivity.",
            }
        except Exception as exc:
            return {"status": "failed", "error": str(exc)}

    def load_dataframe(self, df: pd.DataFrame, table_name: str) -> Dict[str, Any]:
        """Load a DataFrame into PostgreSQL when configured and reachable."""
        status = self.test_connection()
        if status["status"] != "connected":
            return status
        try:
            import psycopg2  # type: ignore
            from psycopg2.extras import execute_values  # type: ignore

            conn = psycopg2.connect(
                host=self.host,
                port=self.port,
                dbname=self.database,
                user=self.user,
                password=self.password,
            )
            cols = list(df.columns)
            values = [tuple(x) for x in df.to_numpy()]
            insert_sql = f"INSERT INTO {table_name} ({', '.join(cols)}) VALUES %s ON CONFLICT DO NOTHING"
            with conn:
                with conn.cursor() as cur:
                    execute_values(cur, insert_sql, values)
            conn.close()
            return {"status": "loaded", "table": table_name, "rows": len(df)}
        except Exception as exc:
            logger.error("PostgreSQL load failed: %s", exc)
            return {"status": "failed", "error": str(exc)}
