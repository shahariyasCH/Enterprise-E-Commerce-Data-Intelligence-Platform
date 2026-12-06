"""
Enterprise E-Commerce Data Intelligence Platform - Streamlit BI Application.

Launch with:
    streamlit run app.py
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from analytics.kpi_calculations import compute_executive_kpis, compute_yoy_comparison
from dashboard.components.charts import (
    PALETTE,
    _apply_clean_layout,
    chart_category_performance,
    chart_channel_contribution,
    chart_daily_sales,
    chart_discount_impact,
    chart_monthly_revenue_profit,
    chart_product_profitability_scatter,
    chart_regional_performance,
    chart_top_products,
    chart_yoy_comparison,
)
from dashboard.components.monitoring import (
    render_ai_analyst,
    render_customer_analytics,
    render_engineering_monitoring,
)
from database.sqlite_manager import SQLiteManager
from etl_pipeline import run_etl_pipeline

st.set_page_config(
    page_title="Enterprise E-Commerce Data Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="auto",
)

st.markdown(
    """
    <style>
    .main {
        background-color: #F8FAFC;
        overflow-x: hidden;
    }
    .main .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 100%;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 12px 14px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        min-width: 0;
    }
    div[data-testid="stMetricLabel"] {
        font-size: 0.8rem;
        color: #64748B;
        font-weight: 600;
    }
    div[data-testid="stMetricValue"],
    div[data-testid="stMetricValue"] > div {
        font-size: clamp(1.02rem, 1.3vw, 1.32rem);
        color: #0F172A;
        font-weight: 700;
        text-overflow: clip;
        overflow: visible;
    }
    .header-banner {
        background: linear-gradient(135deg, #0F172A 0%, #1E3A8A 100%);
        color: #FFFFFF;
        padding: 1.2rem 1.4rem;
        border-radius: 12px;
        margin-bottom: 1.15rem;
    }
    .header-banner h1 {
        margin: 0;
        font-size: clamp(1.18rem, 2.2vw, 1.65rem);
        line-height: 1.25;
        font-weight: 700;
        color: #FFFFFF;
    }
    .header-banner p {
        margin: 0.35rem 0 0 0;
        color: #CBD5E1;
        font-size: clamp(0.8rem, 1.1vw, 0.92rem);
    }
    div[data-baseweb="tab-list"] {
        overflow-x: auto !important;
        -webkit-overflow-scrolling: touch;
        flex-wrap: nowrap !important;
        scrollbar-width: thin;
        gap: 0.25rem;
    }
    button[data-baseweb="tab"] {
        flex-shrink: 0 !important;
        white-space: nowrap !important;
    }

    /* Tablet responsive layout */
    @media (max-width: 1100px) {
        div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) {
            flex-wrap: wrap !important;
            gap: 0.65rem !important;
        }
        div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) > div[data-testid="stColumn"] {
            flex: 1 1 calc(33.333% - 0.65rem) !important;
            min-width: 155px !important;
        }
    }

    /* Mobile responsive layout */
    @media (max-width: 640px) {
        .main .block-container {
            padding: 0.75rem 0.65rem 2rem 0.65rem !important;
        }
        .header-banner {
            padding: 0.95rem 1rem;
            margin-bottom: 0.9rem;
            border-radius: 10px;
        }
        div[data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important;
            gap: 0.55rem !important;
        }
        div[data-testid="stHorizontalBlock"]:has(div[data-testid="stMetric"]) > div[data-testid="stColumn"] {
            flex: 1 1 calc(50% - 0.55rem) !important;
            min-width: calc(50% - 0.55rem) !important;
            max-width: calc(50% - 0.55rem) !important;
        }
        div[data-testid="stHorizontalBlock"]:not(:has(div[data-testid="stMetric"])) > div[data-testid="stColumn"] {
            flex: 1 1 100% !important;
            min-width: 100% !important;
            max-width: 100% !important;
        }
        div[data-testid="stMetric"] {
            padding: 10px 10px;
        }
        div[data-testid="stMetricValue"],
        div[data-testid="stMetricValue"] > div {
            font-size: 1.05rem !important;
        }
        button[data-baseweb="tab"] {
            font-size: 0.84rem !important;
            padding: 8px 10px !important;
        }
        div.stButton > button,
        div.stDownloadButton > button {
            min-height: 44px;
            font-size: 0.92rem;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(ttl=60)
def load_warehouse_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    db = SQLiteManager()
    tx_df = db.query_df("SELECT * FROM sales_transactions ORDER BY order_date;")
    cust_df = db.query_df("SELECT * FROM customers;")
    return tx_df, cust_df


def main() -> None:
    st.markdown(
        """
        <div class="header-banner">
            <h1>Enterprise E-Commerce Data Intelligence Platform</h1>
            <p>End-to-End Data Engineering, Quality Governance, Warehouse Analytics &amp; AI Insights</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    db = SQLiteManager()

    with st.sidebar:
        st.header("Pipeline Controls")
        if st.button("Run / Refresh ETL Pipeline", use_container_width=True, type="primary"):
            with st.spinner("Running end-to-end ETL & quality validation..."):
                summary = run_etl_pipeline()
                st.cache_data.clear()
            st.success(
                f"Loaded {summary['processed_records']:,} records "
                f"(Quality: {summary['quality_score']:.1f}%)"
            )

        st.divider()
        st.header("Analytical Filters")

    tx_df, customers_df = load_warehouse_data()

    if tx_df.empty:
        st.warning(
            "The operational SQLite database is currently empty. "
            "Click **Run / Refresh ETL Pipeline** in the sidebar or run `python etl_pipeline.py`."
        )
        st.stop()

    tx_df["order_date_dt"] = pd.to_datetime(tx_df["order_date"]).dt.date
    min_date = tx_df["order_date_dt"].min()
    max_date = tx_df["order_date_dt"].max()

    with st.sidebar:
        date_range = st.date_input(
            "Order Date Range",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )
        regions_opts = sorted(tx_df["region"].unique().tolist())
        selected_regions = st.multiselect("Region", regions_opts, default=regions_opts)

        cats_opts = sorted(tx_df["category"].unique().tolist())
        selected_cats = st.multiselect("Product Category", cats_opts, default=cats_opts)

        chans_opts = sorted(tx_df["sales_channel"].unique().tolist())
        selected_chans = st.multiselect("Sales Channel", chans_opts, default=chans_opts)

        pay_opts = sorted(tx_df["payment_status"].unique().tolist())
        selected_pay = st.multiselect("Payment Status", pay_opts, default=pay_opts)

    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_dt, end_dt = date_range
    else:
        start_dt, end_dt = min_date, max_date

    filtered_df = tx_df[
        (tx_df["order_date_dt"] >= start_dt)
        & (tx_df["order_date_dt"] <= end_dt)
        & (tx_df["region"].isin(selected_regions))
        & (tx_df["category"].isin(selected_cats))
        & (tx_df["sales_channel"].isin(selected_chans))
        & (tx_df["payment_status"].isin(selected_pay))
    ].copy()

    with st.sidebar:
        st.divider()
        csv_bytes = filtered_df.drop(columns=["order_date_dt"], errors="ignore").to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Export Filtered CSV",
            data=csv_bytes,
            file_name="ecommerce_filtered_analytics.csv",
            mime="text/csv",
            use_container_width=True,
        )
        st.caption(f"Showing {len(filtered_df):,} of {len(tx_df):,} transactions")

    if filtered_df.empty:
        st.warning("No records match the current filter selection. Broaden your sidebar filters.")
        st.stop()

    # Section A: Executive Overview KPI Cards
    kpis = compute_executive_kpis(filtered_df)
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Total Revenue", f"${kpis['total_revenue']:,.2f}")
    k2.metric("Total Profit", f"${kpis['total_profit']:,.2f}")
    k3.metric("Total Orders", f"{kpis['total_orders']:,}")
    k4.metric("Total Customers", f"{kpis['total_customers']:,}")
    k5.metric("Avg Order Value", f"${kpis['avg_order_value']:,.2f}")
    k6.metric("Profit Margin", f"{kpis['profit_margin_pct']:.2f}%")

    tabs = st.tabs(
        [
            "Sales Analytics",
            "Product Analytics",
            "Customer Analytics",
            "Regional Analytics",
            "Marketing & Channels",
            "Data Engineering",
            "AI Business Analyst",
        ]
    )

    # Section B: Sales Analytics
    with tabs[0]:
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(chart_monthly_revenue_profit(filtered_df), use_container_width=True)
        with col2:
            st.plotly_chart(chart_daily_sales(filtered_df), use_container_width=True)

        yoy_df = compute_yoy_comparison(filtered_df)
        if not yoy_df.empty:
            st.plotly_chart(chart_yoy_comparison(filtered_df), use_container_width=True)
        else:
            st.info("Select a date range spanning at least 2 calendar years to view Year-over-Year comparisons.")

    # Section C: Product Analytics
    with tabs[1]:
        c_left, c_right = st.columns(2)
        with c_left:
            st.plotly_chart(chart_top_products(filtered_df, top_n=10), use_container_width=True)
        with c_right:
            st.plotly_chart(chart_category_performance(filtered_df), use_container_width=True)

        c_scat, c_units = st.columns([1.2, 1])
        with c_scat:
            st.plotly_chart(chart_product_profitability_scatter(filtered_df), use_container_width=True)
        with c_units:
            cat_units = (
                filtered_df.groupby("category", as_index=False)
                .agg(units_sold=("quantity", "sum"), revenue=("revenue", "sum"), profit=("profit", "sum"))
                .sort_values("units_sold", ascending=False)
            )
            fig_u = px.bar(
                cat_units,
                x="category",
                y="units_sold",
                color="category",
                color_discrete_sequence=PALETTE,
                labels={"units_sold": "Units Sold", "category": "Category"},
            )
            st.plotly_chart(_apply_clean_layout(fig_u, "Units Sold by Category"), use_container_width=True)

        st.markdown("**Low-Performing Products (Bottom 10 by Revenue)**")
        low_prods = (
            filtered_df.groupby(["product_id", "product_name", "category"], as_index=False)
            .agg(units_sold=("quantity", "sum"), revenue=("revenue", "sum"), profit=("profit", "sum"))
            .sort_values("revenue", ascending=True)
            .head(10)
        )
        low_prods["margin_pct"] = (low_prods["profit"] / low_prods["revenue"].replace(0, pd.NA) * 100).fillna(0).round(2)
        st.dataframe(low_prods, use_container_width=True, hide_index=True)

    # Section D: Customer Analytics
    with tabs[2]:
        render_customer_analytics(filtered_df, customers_df)

    # Section E: Regional Analytics
    with tabs[3]:
        st.plotly_chart(chart_regional_performance(filtered_df), use_container_width=True)
        reg_tbl = (
            filtered_df.groupby("region", as_index=False)
            .agg(
                orders=("order_id", "nunique"),
                customers=("customer_id", "nunique"),
                units_sold=("quantity", "sum"),
                revenue=("revenue", "sum"),
                profit=("profit", "sum"),
                avg_order_value=("revenue", "mean"),
            )
            .sort_values("revenue", ascending=False)
        )
        reg_tbl["profit_margin_pct"] = (
            reg_tbl["profit"] / reg_tbl["revenue"].replace(0, pd.NA) * 100
        ).fillna(0).round(2)
        reg_tbl["avg_order_value"] = reg_tbl["avg_order_value"].round(2)
        st.dataframe(reg_tbl, use_container_width=True, hide_index=True)

    # Section F: Marketing & Channel Analytics
    with tabs[4]:
        m_left, m_right = st.columns(2)
        with m_left:
            st.plotly_chart(chart_channel_contribution(filtered_df), use_container_width=True)
        with m_right:
            st.plotly_chart(chart_discount_impact(filtered_df), use_container_width=True)

        chan_tbl = (
            filtered_df.groupby("sales_channel", as_index=False)
            .agg(
                orders=("order_id", "nunique"),
                units=("quantity", "sum"),
                revenue=("revenue", "sum"),
                profit=("profit", "sum"),
                discounts=("discount", "sum"),
            )
            .sort_values("revenue", ascending=False)
        )
        chan_tbl["revenue_share_pct"] = (chan_tbl["revenue"] / chan_tbl["revenue"].sum() * 100).round(2)
        st.dataframe(chan_tbl, use_container_width=True, hide_index=True)

    # Section G: Data Engineering Monitoring
    with tabs[5]:
        render_engineering_monitoring(db)

    # Section H: AI Business Analyst
    with tabs[6]:
        render_ai_analyst()


if __name__ == "__main__":
    main()
