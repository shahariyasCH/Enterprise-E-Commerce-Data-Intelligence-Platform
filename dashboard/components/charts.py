"""
Reusable Plotly Chart Builders for the Enterprise E-Commerce BI Dashboard.
"""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

PALETTE = ["#2563EB", "#0EA5E9", "#10B981", "#F59E0B", "#8B5CF6", "#EC4899"]


def _apply_clean_layout(fig: go.Figure, title: str, height: int = 380) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=14, color="#0F172A")),
        height=height,
        autosize=True,
        margin=dict(l=12, r=12, t=44, b=52),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(255,255,255,1)",
        font=dict(color="#334155", size=11),
        legend=dict(orientation="h", yanchor="top", y=-0.22, xanchor="center", x=0.5),
        xaxis=dict(showgrid=False, linecolor="#E2E8F0", automargin=True),
        yaxis=dict(gridcolor="#F1F5F9", linecolor="#E2E8F0", automargin=True),
    )
    return fig


def chart_monthly_revenue_profit(df: pd.DataFrame) -> go.Figure:
    monthly = (
        df.groupby("year_month", as_index=False)
        .agg(revenue=("revenue", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"))
        .sort_values("year_month")
    )
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=monthly["year_month"],
            y=monthly["revenue"],
            name="Revenue ($)",
            marker_color="#2563EB",
            opacity=0.88,
        )
    )
    fig.add_trace(
        go.Scatter(
            x=monthly["year_month"],
            y=monthly["profit"],
            name="Profit ($)",
            mode="lines+markers",
            line=dict(color="#10B981", width=3),
            marker=dict(size=6),
        )
    )
    return _apply_clean_layout(fig, "Monthly Revenue & Profit Trend")


def chart_daily_sales(df: pd.DataFrame) -> go.Figure:
    daily = (
        df.groupby("order_date", as_index=False)
        .agg(revenue=("revenue", "sum"), orders=("order_id", "nunique"))
        .sort_values("order_date")
    )
    fig = px.area(
        daily,
        x="order_date",
        y="revenue",
        color_discrete_sequence=["#0EA5E9"],
    )
    return _apply_clean_layout(fig, "Daily Sales Revenue Trend")


def chart_yoy_comparison(df: pd.DataFrame) -> go.Figure:
    yoy = (
        df.groupby(["order_year", "order_month"], as_index=False)
        .agg(revenue=("revenue", "sum"), profit=("profit", "sum"))
        .sort_values(["order_month", "order_year"])
    )
    yoy["year_str"] = yoy["order_year"].astype(str)
    fig = px.line(
        yoy,
        x="order_month",
        y="revenue",
        color="year_str",
        markers=True,
        color_discrete_sequence=PALETTE,
        labels={"order_month": "Month", "revenue": "Revenue ($)", "year_str": "Year"},
    )
    fig.update_xaxes(dtick=1)
    return _apply_clean_layout(fig, "Year-over-Year Monthly Revenue Comparison")


def chart_top_products(df: pd.DataFrame, top_n: int = 10) -> go.Figure:
    prods = (
        df.groupby(["product_name", "category"], as_index=False)
        .agg(revenue=("revenue", "sum"), profit=("profit", "sum"), units=("quantity", "sum"))
        .sort_values("revenue", ascending=False)
        .head(top_n)
        .sort_values("revenue", ascending=True)
    )
    fig = px.bar(
        prods,
        x="revenue",
        y="product_name",
        color="category",
        orientation="h",
        color_discrete_sequence=PALETTE,
        labels={"revenue": "Revenue ($)", "product_name": ""},
    )
    return _apply_clean_layout(fig, f"Top {top_n} Products by Revenue", height=420)


def chart_category_performance(df: pd.DataFrame) -> go.Figure:
    cats = (
        df.groupby("category", as_index=False)
        .agg(revenue=("revenue", "sum"), profit=("profit", "sum"), units=("quantity", "sum"))
        .sort_values("revenue", ascending=False)
    )
    fig = go.Figure()
    fig.add_trace(go.Bar(x=cats["category"], y=cats["revenue"], name="Revenue ($)", marker_color="#2563EB"))
    fig.add_trace(go.Bar(x=cats["category"], y=cats["profit"], name="Profit ($)", marker_color="#10B981"))
    fig.update_layout(barmode="group")
    return _apply_clean_layout(fig, "Category Revenue vs. Profit")


def chart_product_profitability_scatter(df: pd.DataFrame) -> go.Figure:
    prods = (
        df.groupby(["product_name", "category"], as_index=False)
        .agg(revenue=("revenue", "sum"), profit=("profit", "sum"), units=("quantity", "sum"))
    )
    prods["margin_pct"] = (prods["profit"] / prods["revenue"].replace(0, pd.NA) * 100).fillna(0).round(2)
    fig = px.scatter(
        prods,
        x="revenue",
        y="margin_pct",
        size="units",
        color="category",
        hover_name="product_name",
        color_discrete_sequence=PALETTE,
        labels={"revenue": "Revenue ($)", "margin_pct": "Profit Margin (%)"},
    )
    return _apply_clean_layout(fig, "Product Profitability Matrix (Revenue vs. Margin %)")


def chart_regional_performance(df: pd.DataFrame) -> go.Figure:
    regs = (
        df.groupby("region", as_index=False)
        .agg(revenue=("revenue", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"))
        .sort_values("revenue", ascending=False)
    )
    fig = go.Figure()
    fig.add_trace(go.Bar(x=regs["region"], y=regs["revenue"], name="Revenue ($)", marker_color="#0EA5E9"))
    fig.add_trace(go.Bar(x=regs["region"], y=regs["profit"], name="Profit ($)", marker_color="#10B981"))
    fig.update_layout(barmode="group")
    return _apply_clean_layout(fig, "Regional Sales & Profit Comparison")


def chart_channel_contribution(df: pd.DataFrame) -> go.Figure:
    chans = (
        df.groupby("sales_channel", as_index=False)
        .agg(revenue=("revenue", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"))
        .sort_values("revenue", ascending=False)
    )
    fig = px.pie(
        chans,
        names="sales_channel",
        values="revenue",
        hole=0.52,
        color_discrete_sequence=PALETTE,
    )
    return _apply_clean_layout(fig, "Revenue Contribution by Sales Channel")


def chart_discount_impact(df: pd.DataFrame) -> go.Figure:
    temp = df.copy()
    temp["discount_band"] = pd.cut(
        temp["discount_pct"],
        bins=[-0.01, 0.0, 5.0, 12.0, 100.0],
        labels=["No Discount (0%)", "Low (1-5%)", "Medium (6-12%)", "High (>12%)"],
    )
    bands = (
        temp.groupby("discount_band", observed=False, as_index=False)
        .agg(revenue=("revenue", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"))
    )
    bands["margin_pct"] = (bands["profit"] / bands["revenue"].replace(0, pd.NA) * 100).fillna(0).round(2)
    fig = px.bar(
        bands,
        x="discount_band",
        y="margin_pct",
        color="orders",
        text="margin_pct",
        color_continuous_scale="Blues",
        labels={"discount_band": "Discount Band", "margin_pct": "Avg Profit Margin (%)"},
    )
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    return _apply_clean_layout(fig, "Discount Impact on Profit Margin %")
