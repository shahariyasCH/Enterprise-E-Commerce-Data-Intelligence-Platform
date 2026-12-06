"""
Automated UI & Data Verification Test for the Streamlit BI Dashboard.
"""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from config import PATHS
from etl_pipeline import run_etl_pipeline


def test_streamlit_dashboard_loads_and_renders_real_kpis() -> None:
    if not PATHS.db_path.exists():
        run_etl_pipeline(num_synthetic_records=1100)

    app_path = Path(__file__).resolve().parents[1] / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=20)
    at.run()

    assert not at.exception, f"Streamlit app raised exception: {at.exception}"
    # Verify Executive KPI metrics rendered
    assert len(at.metric) >= 6
    labels = [m.label for m in at.metric[:6]]
    assert "Total Revenue" in labels
    assert "Total Profit" in labels
    assert "Total Orders" in labels
    assert "Profit Margin" in labels
