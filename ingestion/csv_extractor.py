"""
CSV Data Extractor.

Reads raw CSV sales files safely without mutating the original source file,
computes file integrity metadata (SHA-256, byte size, row count), and archives
a timestamped immutable raw copy when requested.
"""

from __future__ import annotations

import hashlib
import logging
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd

from config import PATHS

logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:
    dataframe: pd.DataFrame
    source_path: str
    row_count: int
    column_count: int
    sha256: str
    extracted_at: str
    source_type: str = "csv"


def _compute_sha256(file_path: Path) -> str:
    hasher = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def extract_from_csv(
    csv_path: Optional[Path] = None,
    archive_raw: bool = True,
) -> ExtractionResult:
    """
    Extract raw e-commerce sales records from a CSV file.

    Never modifies the original source file. Optionally stores an immutable
    raw archive snapshot under `data/raw/archive/`.
    """
    PATHS.ensure_directories()
    target = Path(csv_path) if csv_path else PATHS.raw_dir / "raw_ecommerce_sales.csv"

    if not target.exists():
        raise FileNotFoundError(f"Source CSV file not found: {target}")

    df = pd.read_csv(target, dtype=str, keep_default_na=True)
    sha256 = _compute_sha256(target)
    extracted_at = datetime.now(timezone.utc).isoformat()

    if archive_raw:
        archive_dir = PATHS.raw_dir / "archive"
        archive_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        archive_file = archive_dir / f"{target.stem}_{stamp}.csv"
        shutil.copy2(target, archive_file)
        logger.debug("Archived immutable raw snapshot to %s", archive_file)

    logger.info("Extracted %d rows and %d columns from %s", len(df), len(df.columns), target)
    return ExtractionResult(
        dataframe=df,
        source_path=str(target),
        row_count=len(df),
        column_count=len(df.columns),
        sha256=sha256,
        extracted_at=extracted_at,
        source_type="csv",
    )
