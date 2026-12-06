"""
Snowflake Connection Manager.

Reads credentials strictly from environment variables (`SNOWFLAKE_CONFIG`).
Never hardcodes credentials and never reports a connection or upload as
successful unless verified against a live Snowflake session.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Dict, Iterator

from config import SNOWFLAKE_CONFIG

logger = logging.getLogger(__name__)


def get_snowflake_status() -> Dict[str, Any]:
    """Check whether Snowflake credentials and Python connector are available."""
    if not SNOWFLAKE_CONFIG.is_configured:
        return {
            "configured": False,
            "status": "not_configured",
            "reason": "Set SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, and SNOWFLAKE_PASSWORD in .env.",
        }
    try:
        import snowflake.connector  # type: ignore  # noqa: F401

        return {
            "configured": True,
            "status": "ready",
            "account": SNOWFLAKE_CONFIG.account,
            "database": SNOWFLAKE_CONFIG.database,
            "schema": SNOWFLAKE_CONFIG.schema,
        }
    except ImportError:
        return {
            "configured": True,
            "status": "connector_missing",
            "reason": "Install snowflake-connector-python[pandas] to connect to Snowflake.",
        }


@contextmanager
def snowflake_connection() -> Iterator[Any]:
    """Open an authenticated Snowflake connection using environment configuration."""
    if not SNOWFLAKE_CONFIG.is_configured:
        raise RuntimeError(
            "Snowflake credentials are not configured. Populate .env from .env.example."
        )

    import snowflake.connector  # type: ignore

    conn = snowflake.connector.connect(
        account=SNOWFLAKE_CONFIG.account,
        user=SNOWFLAKE_CONFIG.user,
        password=SNOWFLAKE_CONFIG.password,
        role=SNOWFLAKE_CONFIG.role,
        warehouse=SNOWFLAKE_CONFIG.warehouse,
        database=SNOWFLAKE_CONFIG.database,
        schema=SNOWFLAKE_CONFIG.schema,
    )
    try:
        yield conn
    finally:
        conn.close()
