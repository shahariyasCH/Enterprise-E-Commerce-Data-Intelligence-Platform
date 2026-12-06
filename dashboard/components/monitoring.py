"""
Dashboard Components for Data Engineering Monitoring, Customer Analytics,
and AI Business Intelligence.
"""

from __future__ import annotations

import json
from typing import Dict

import pandas as pd
import plotly.express as px
import streamlit as st

from ai_analytics.business_analyst import AIBusinessAnalyst
from config import PATHS
from dashboard.components.charts import PALETTE, _apply_clean_layout
from database.sqlite_manager import SQLiteManager


def render_customer_analytics(df: pd.DataFrame, customers_df: pd.DataFrame) -> None:
    """Section D: Customer Analytics."""
    st.subheader("Customer Intelligence & Retention")
    cust_orders = (
        df.groupby(["customer_id", "customer_name"], as_index=False)
        .agg(
            order_count=("order_id", "nunique"),
            total_revenue=("revenue", "sum"),
            total_profit=("profit", "sum"),
            units=("quantity", "sum"),
        )
    )
    if not customers_df.empty and "segment" in customers_df.columns:
        cust_orders = cust_orders.merge(
            customers_df[["customer_id", "segment"]], on="customer_id", how="left"
        )
    else:
        cust_orders["segment"] = "Regular"

    cust_orders["customer_type"] = cust_orders["order_count"].apply(
        lambda x: "Returning (>1 Order)" if x > 1 else "New / One-Time"
    )

    c1, c2, c3, c4 = st.columns(4)
    total_cust = len(cust_orders)
    returning_cnt = int((cust_orders["order_count"] > 1).sum())
    repeat_rate = round((returning_cnt / total_cust) * 100.0, 1) if total_cust else 0.0
    avg_freq = round(float(cust_orders["order_count"].mean()), 2) if total_cust else 0.0

    c1.metric("Active Customers", f"{total_cust:,}")
    c2.metric("Returning Customers", f"{returning_cnt:,}")
    c3.metric("Repeat Purchase Rate", f"{repeat_rate:.1f}%")
    c4.metric("Avg Orders / Customer", f"{avg_freq:.2f}")

    col_left, col_right = st.columns(2)
    with col_left:
        type_summary = (
            cust_orders.groupby("customer_type", as_index=False)
            .agg(customers=("customer_id", "count"), revenue=("total_revenue", "sum"))
        )
        fig = px.pie(
            type_summary,
            names="customer_type",
            values="revenue",
            hole=0.5,
            color_discrete_sequence=["#2563EB", "#94A3B8"],
        )
        st.plotly_chart(_apply_clean_layout(fig, "New vs. Returning Customer Revenue"), use_container_width=True)

    with col_right:
        seg_summary = (
            cust_orders.groupby("segment", as_index=False)
            .agg(customers=("customer_id", "count"), revenue=("total_revenue", "sum"))
            .sort_values("revenue", ascending=False)
        )
        fig2 = px.bar(
            seg_summary,
            x="segment",
            y="revenue",
            color="segment",
            color_discrete_sequence=PALETTE,
            labels={"segment": "Customer Segment", "revenue": "Revenue ($)"},
        )
        st.plotly_chart(_apply_clean_layout(fig2, "Revenue by Customer Segment"), use_container_width=True)

    col_freq, col_top = st.columns([1, 1.4])
    with col_freq:
        freq_dist = cust_orders["order_count"].value_counts().sort_index().reset_index()
        freq_dist.columns = ["orders_placed", "customer_count"]
        fig_freq = px.bar(
            freq_dist,
            x="orders_placed",
            y="customer_count",
            color_discrete_sequence=["#0EA5E9"],
            labels={"orders_placed": "Orders Placed", "customer_count": "Customers"},
        )
        st.plotly_chart(_apply_clean_layout(fig_freq, "Customer Purchase Frequency Distribution"), use_container_width=True)

    with col_top:
        st.markdown("**Top 10 Customers by Revenue**")
        top_cust = cust_orders.sort_values("total_revenue", ascending=False).head(10).copy()
        top_cust["total_revenue"] = top_cust["total_revenue"].map("${:,.2f}".format)
        top_cust["total_profit"] = top_cust["total_profit"].map("${:,.2f}".format)
        st.dataframe(
            top_cust[["customer_id", "customer_name", "segment", "order_count", "total_revenue", "total_profit"]],
            use_container_width=True,
            hide_index=True,
        )


def render_engineering_monitoring(db: SQLiteManager) -> None:
    """Section G: Data Engineering Monitoring & Quality Audit."""
    st.subheader("Pipeline Telemetry & Data Quality Governance")
    runs_df = db.query_df("SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 20;")

    if runs_df.empty:
        st.info("No pipeline run logs recorded yet.")
    else:
        latest = runs_df.iloc[0]
        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("Pipeline Status", str(latest["status"]))
        m2.metric("Source Records", f"{int(latest['source_records']):,}")
        m3.metric("Loaded Records", f"{int(latest['processed_records']):,}")
        m4.metric("Rejected Records", f"{int(latest['rejected_records']):,}")
        m5.metric("Data Quality Score", f"{float(latest['quality_score']):.2f}%")
        m6.metric("Duration", f"{float(latest['duration_seconds']):.2f}s")

        st.caption(f"Last Execution: `{latest['run_id']}` at `{latest['completed_at']}`")

        st.markdown("**Recent Pipeline Executions**")
        st.dataframe(runs_df, use_container_width=True, hide_index=True)

    # Quality report inspection
    report_path = PATHS.quality_reports_dir / "latest_quality_report.json"
    if report_path.exists():
        report = json.loads(report_path.read_text(encoding="utf-8"))
        c_raw, c_post = st.columns(2)
        with c_raw:
            raw_q = report.get("raw_validation", {})
            st.markdown("**Pre-Clean Raw Data Inspection**")
            st.write(
                f"Engine: `{raw_q.get('engine')}` | Valid: **{raw_q.get('valid_rows', 0):,} / {raw_q.get('total_rows', 0):,}** "
                f"({raw_q.get('success_percentage', 0):.2f}%)"
            )
            st.dataframe(pd.DataFrame(raw_q.get("all_rules", [])), use_container_width=True, hide_index=True)

        with c_post:
            post_q = report.get("post_etl_validation", {})
            st.markdown("**Post-ETL Warehouse Quality Gate**")
            st.write(
                f"Engine: `{post_q.get('engine')}` | Valid: **{post_q.get('valid_rows', 0):,} / {post_q.get('total_rows', 0):,}** "
                f"({post_q.get('success_percentage', 0):.2f}%)"
            )
            st.dataframe(pd.DataFrame(post_q.get("all_rules", [])), use_container_width=True, hide_index=True)

    rejected_df = db.query_df(
        "SELECT run_id, order_id, rejection_reason, rejected_at FROM rejected_records ORDER BY id DESC LIMIT 100;"
    )
    if not rejected_df.empty:
        st.markdown("**Quarantined Records Breakdown**")
        reason_counts = rejected_df["rejection_reason"].value_counts().reset_index()
        reason_counts.columns = ["rejection_reason", "count"]
        col_chart, col_tbl = st.columns([1, 1.5])
        with col_chart:
            fig_rej = px.bar(
                reason_counts,
                x="rejection_reason",
                y="count",
                color_discrete_sequence=["#EF4444"],
            )
            st.plotly_chart(_apply_clean_layout(fig_rej, "Quarantined Records by Reason", height=320), use_container_width=True)
        with col_tbl:
            st.dataframe(rejected_df.head(25), use_container_width=True, hide_index=True)


def render_ai_analyst() -> None:
    """Section H: AI-Powered Business Intelligence Analyst."""
    st.subheader("AI Business Intelligence Analyst")
    st.caption(
        "Grounded strictly in verified SQLite metrics. Uses Gemini or OpenAI when configured in `.env` "
        "or entered for the current session below, and falls back to the deterministic engine offline."
    )

    with st.expander("Configure Live AI Provider (Gemini / OpenAI API Key)", expanded=False):
        provider = st.radio("Select Provider", ["Gemini", "OpenAI"], horizontal=True)
        session_key = st.text_input(
            f"Enter {provider} API Key (session-only unless saved in .env):",
            type="password",
            key="ai_session_api_key",
        )
        st.caption("Or paste `GEMINI_API_KEY=...` / `OPENAI_API_KEY=...` directly inside your `.env` file and save.")

    gemini_override = session_key.strip() if provider == "Gemini" and session_key else None
    openai_override = session_key.strip() if provider == "OpenAI" and session_key else None

    sample_questions = [
        "What is our total revenue?",
        "Which category generates the most profit?",
        "Which region is underperforming?",
        "What are the sales trends?",
        "Why did revenue decrease?",
        "Which products should receive more attention?",
        "What business actions do you recommend?",
    ]

    if "ai_question" not in st.session_state:
        st.session_state["ai_question"] = sample_questions[6]

    cols = st.columns(4)
    for idx, q in enumerate(sample_questions):
        if cols[idx % 4].button(q, key=f"ai_preset_{idx}", use_container_width=True):
            st.session_state["ai_question"] = q

    user_q = st.text_input("Ask an executive business question:", value=st.session_state["ai_question"])
    if st.button("Analyze Verified Data", type="primary") or user_q:
        analyst = AIBusinessAnalyst(
            gemini_api_key=gemini_override,
            openai_api_key=openai_override,
        )
        response: Dict = analyst.answer_question(user_q)
        st.info(f"Analysis Engine: `{response['mode']}`")
        st.markdown(response["answer"])
        with st.expander("View Verified SQL Context Passed to Analyst"):
            st.json(response.get("verified_context", {}))
