"""
Data Quality Report Generator.

Persists machine-readable JSON and human-readable Markdown validation reports
under `quality/reports/` for both raw pre-clean inspection and post-ETL output.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

from config import PATHS
from quality.validation import ValidationSummary


def save_quality_report(
    raw_summary: ValidationSummary,
    cleaned_summary: ValidationSummary,
    cleaning_metrics: Dict[str, object],
    output_dir: Optional[Path] = None,
) -> Dict[str, Path]:
    """Save JSON and Markdown data quality reports."""
    PATHS.ensure_directories()
    target_dir = Path(output_dir) if output_dir else PATHS.quality_reports_dir
    target_dir.mkdir(parents=True, exist_ok=True)

    generated_at = datetime.now(timezone.utc).isoformat()
    payload = {
        "generated_at": generated_at,
        "raw_validation": asdict(raw_summary),
        "post_etl_validation": asdict(cleaned_summary),
        "cleaning_remediation": cleaning_metrics,
    }

    json_path = target_dir / "latest_quality_report.json"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    md_lines = [
        "# Data Quality Validation Report",
        "",
        f"- **Generated At (UTC):** {generated_at}",
        f"- **Validation Engine:** `{cleaned_summary.engine}`",
        "",
        "## 1. Raw Dataset Inspection (Pre-Cleaning)",
        f"- **Total Rows Inspected:** {raw_summary.total_rows:,}",
        f"- **Valid Rows:** {raw_summary.valid_rows:,}",
        f"- **Invalid Rows:** {raw_summary.invalid_rows:,}",
        f"- **Validation Success %:** {raw_summary.success_percentage:.2f}%",
        f"- **Failed Rules:** {raw_summary.rules_failed} / {raw_summary.rules_evaluated}",
        "",
        "| Rule | Status | Failed Count | Details |",
        "|---|---|---:|---|",
    ]
    for r in raw_summary.all_rules:
        status_lbl = "PASS" if r["passed"] else "FAIL"
        md_lines.append(f"| `{r['rule_name']}` | {status_lbl} | {r['failed_count']} | {r['details']} |")

    md_lines.extend(
        [
            "",
            "## 2. Post-ETL Dataset Validation (Loaded Warehouse)",
            f"- **Total Rows Inspected:** {cleaned_summary.total_rows:,}",
            f"- **Valid Rows:** {cleaned_summary.valid_rows:,}",
            f"- **Invalid Rows:** {cleaned_summary.invalid_rows:,}",
            f"- **Validation Success %:** {cleaned_summary.success_percentage:.2f}%",
            f"- **Overall Gate:** {'PASSED' if cleaned_summary.passed else 'FAILED'}",
            "",
            "| Rule | Status | Failed Count | Details |",
            "|---|---|---:|---|",
        ]
    )
    for r in cleaned_summary.all_rules:
        status_lbl = "PASS" if r["passed"] else "FAIL"
        md_lines.append(f"| `{r['rule_name']}` | {status_lbl} | {r['failed_count']} | {r['details']} |")

    md_path = target_dir / "latest_quality_report.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    return {"json": json_path, "markdown": md_path}
