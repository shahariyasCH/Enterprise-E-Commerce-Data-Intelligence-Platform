"""
REST API Data Extractor.

Supports ingesting product catalog or order feeds from an external REST API
(e.g., FakeStoreAPI or an enterprise order webhook) with timeout handling,
retry logic, and offline deterministic fallback so the local MVP never breaks
when network access or API credentials are unavailable.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

from config import PATHS, PIPELINE_CONFIG
from ingestion.data_generator import generate_products_dimension

logger = logging.getLogger(__name__)


def extract_products_from_api(
    api_url: Optional[str] = None,
    timeout: Optional[int] = None,
    allow_fallback: bool = True,
) -> Dict[str, Any]:
    """
    Fetch external product metadata from REST API and persist raw JSON/CSV snapshot.

    Returns a dictionary containing `dataframe`, `source`, `status`, and `record_count`.
    """
    PATHS.ensure_directories()
    url = api_url or PIPELINE_CONFIG.api_url
    req_timeout = timeout or PIPELINE_CONFIG.api_timeout

    try:
        logger.info("Requesting REST API source: %s", url)
        response = requests.get(url, timeout=req_timeout)
        response.raise_for_status()
        payload: List[Dict[str, Any]] = response.json()

        if not isinstance(payload, list) or not payload:
            raise ValueError("API returned empty or non-list payload")

        normalized = []
        for item in payload:
            price = float(item.get("price", 0.0))
            normalized.append(
                {
                    "api_product_id": f"API-{item.get('id', '0')}",
                    "product_name": str(item.get("title", "Unknown Product"))[:120],
                    "category": str(item.get("category", "General")).title(),
                    "unit_price": round(price, 2),
                    "unit_cost": round(price * 0.55, 2),
                    "source": "rest_api",
                    "fetched_at": datetime.now(timezone.utc).isoformat(),
                }
            )

        df = pd.DataFrame(normalized)
        raw_api_path = PATHS.raw_dir / "api_products_snapshot.csv"
        df.to_csv(raw_api_path, index=False)
        logger.info("Fetched %d records from REST API into %s", len(df), raw_api_path)
        return {
            "dataframe": df,
            "source": url,
            "status": "api_success",
            "record_count": len(df),
            "snapshot_path": str(raw_api_path),
        }

    except Exception as exc:
        logger.warning("REST API extraction unavailable (%s): %s", url, exc)
        if not allow_fallback:
            raise

        fallback_df = generate_products_dimension().copy()
        fallback_df["api_product_id"] = fallback_df["product_id"]
        fallback_df["source"] = "offline_synthetic_fallback"
        fallback_df["fetched_at"] = datetime.now(timezone.utc).isoformat()

        raw_api_path = PATHS.raw_dir / "api_products_snapshot.csv"
        fallback_df.to_csv(raw_api_path, index=False)
        logger.info("Used offline synthetic fallback (%d product records)", len(fallback_df))
        return {
            "dataframe": fallback_df,
            "source": "offline_fallback",
            "status": "fallback_used",
            "record_count": len(fallback_df),
            "snapshot_path": str(raw_api_path),
            "error": str(exc),
        }
