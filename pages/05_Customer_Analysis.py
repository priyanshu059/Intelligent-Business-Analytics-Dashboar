"""
pages/05_Customer_Analysis.py
Customer trends, AOV distribution, repeat vs new customers, RFM segmentation.
"""
from __future__ import annotations

import sys
from pathlib import Path
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from src.kpi_calculator import calculate_kpis, apply_filters
from src.chart_builder import ChartBuilder, _INDIGO, _VIOLET, _CYAN, _EMERALD, _AMBER, _RED, _PALETTE, _BASE_LAYOUT

st.set_page_config(page_title="Customer Analysis — BizAnalytics", layout="wide", page_icon="👥")

css_path = ROOT / "assets" / "style.css"
if css_path.exists():
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

if st.session_state.get("df_clean") is None:
    st.warning("⬅️ Please upload data from the **Home** page first.")
    st.stop()

df_clean = st.session_state["df_clean"]
cfg = st.session_state["col_config"]
filters = st.session_state.get("_filters", {})
df = apply_filters(df_clean, cfg,
                   date_range=filters.get("date_range"),
                   regions=filters.get("regions"),
                   categories=filters.get("categories"))

kpi = calculate_kpis(df, cfg)
cust_col = cfg.get("customer_id_col")
rev_col = cfg.get("revenue_col")
date_col = cfg.get("date_col")
order_col = cfg.get("order_id_col")

st.title("👥 Customer Analysis")
st.divider()

if not cust_col or cust_col not in df.columns:
    st.info("Map a **Customer ID** column to unlock customer analysis.")
    st.stop()

# ---------------------------------------------------------------------------
# KPI row
# ---------------------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("👥 Unique Customers", f"{kpi.total_customers:,}")
c2.metric("🛒 Avg Order Value", f"${kpi.average_order_value:,.2f}")
if rev_col and rev_col in df.columns:
    rev_per_cust = kpi.total_revenue / max(kpi.total_customers, 1)
    c3.metric("💰 Revenue / Customer", f"${rev_per_cust:,.2f}")
if order_col and order_col in df.columns:
    orders_per_cust = df.groupby(cust_col)[order_col].nunique().mean()
    c4.metric("📦 Orders / Customer", f"{orders_per_cust:.1f}")

st.divider()

# ---------------------------------------------------------------------------
# Customer trend over time
# ---------------------------------------------------------------------------
if "year_month" in df.columns:
    st.subheader("📈 Unique Customers Over Time")
    fig = ChartBuilder.customer_trend(df, cust_col)
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# AOV distribution
# ---------------------------------------------------------------------------
if rev_col and rev_col in df.columns:
    st.subheader("🛒 Order Value Distribution")
    col_l, col_r = st.columns(2)

    with col_l:
        fig = ChartBuilder.order_value_dist(df, rev_col)
        st.plotly_chart(fig, use_container_width=True)

    with col_r:
        # Revenue per customer distribution
        rev_per_cust_series = df.groupby(cust_col)[rev_col].sum()
        fig2 = go.Figure(go.Histogram(
            x=rev_per_cust_series.values,
            nbinsx=30,
            marker=dict(color=_CYAN, opacity=0.8, line=dict(color=_VIOLET, width=0.5)),
        ))
        fig2.update_layout(**_BASE_LAYOUT,
                           title=dict(text="Revenue per Customer Distribution", font=dict(color="#c4b5fd")))
        fig2.update_xaxes(title="Total Revenue per Customer ($)")
        fig2.update_yaxes(title="Count", gridcolor="rgba(255,255,255,0.05)")
        st.plotly_chart(fig2, use_container_width=True)

# ---------------------------------------------------------------------------
# Repeat vs New Customers (if date col available)
# ---------------------------------------------------------------------------
if date_col and date_col in df.columns and pd.api.types.is_datetime64_any_dtype(df[date_col]):
    st.subheader("🔄 Repeat vs New Customers")

    if "year_month" in df.columns:
        months = sorted(df["year_month"].unique())

        repeat_counts = []
        new_counts = []
        seen = set()

        for m in months:
            m_customers = set(df[df["year_month"] == m][cust_col].dropna().unique())
            new = m_customers - seen
            repeat = m_customers & seen
            new_counts.append(len(new))
            repeat_counts.append(len(repeat))
            seen |= m_customers

        fig3 = go.Figure()
        fig3.add_trace(go.Bar(name="New Customers", x=months, y=new_counts,
                               marker_color=_EMERALD, opacity=0.85))
        fig3.add_trace(go.Bar(name="Repeat Customers", x=months, y=repeat_counts,
                               marker_color=_INDIGO, opacity=0.85))
        fig3.update_layout(**_BASE_LAYOUT, barmode="stack",
                           title=dict(text="New vs Repeat Customers per Month",
                                      font=dict(color="#c4b5fd")),
                           xaxis=dict(showgrid=False))
        st.plotly_chart(fig3, use_container_width=True)

# ---------------------------------------------------------------------------
# RFM Segmentation (if all required columns available)
# ---------------------------------------------------------------------------
if (rev_col and rev_col in df.columns and
        date_col and date_col in df.columns and
        pd.api.types.is_datetime64_any_dtype(df[date_col])):

    st.subheader("🎯 RFM Customer Segmentation")
    st.caption(
        "**R**ecency (days since last purchase) · "
        "**F**requency (number of orders) · "
        "**M**onetary (total spend)"
    )

    snapshot_date = df[date_col].max() + pd.Timedelta(days=1)
    order_id_col = order_col if order_col and order_col in df.columns else None

    rfm = df.groupby(cust_col).agg(
        Recency=(date_col, lambda x: (snapshot_date - x.max()).days),
        Frequency=(order_id_col if order_id_col else rev_col,
                   "nunique" if order_id_col else "count"),
        Monetary=(rev_col, "sum"),
    ).reset_index()

    # Score 1–4 per dimension (quartile-based)
    for col_name in ["Recency", "Frequency", "Monetary"]:
        try:
            if col_name == "Recency":
                rfm[f"{col_name}_Score"] = pd.qcut(rfm[col_name], 4, labels=[4, 3, 2, 1])
            else:
                rfm[f"{col_name}_Score"] = pd.qcut(rfm[col_name].rank(method="first"), 4, labels=[1, 2, 3, 4])
        except Exception:
            rfm[f"{col_name}_Score"] = 2

    rfm["RFM_Score"] = (
        rfm["Recency_Score"].astype(int) +
        rfm["Frequency_Score"].astype(int) +
        rfm["Monetary_Score"].astype(int)
    )

    def _segment(score: int) -> str:
        if score >= 10:
            return "Champions"
        if score >= 8:
            return "Loyal Customers"
        if score >= 6:
            return "Potential Loyalists"
        if score >= 4:
            return "At Risk"
        return "Lost / Churned"

    rfm["Segment"] = rfm["RFM_Score"].apply(_segment)

    segment_colors = {
        "Champions":           _EMERALD,
        "Loyal Customers":     _INDIGO,
        "Potential Loyalists": _CYAN,
        "At Risk":             _AMBER,
        "Lost / Churned":      _RED,
    }

    # Segment distribution
    seg_counts = rfm["Segment"].value_counts().reset_index()
    seg_counts.columns = ["Segment", "Count"]

    col_rfm1, col_rfm2 = st.columns(2)
    with col_rfm1:
        fig_seg = px.pie(seg_counts, names="Segment", values="Count",
                         color="Segment",
                         color_discrete_map=segment_colors,
                         hole=0.45)
        fig_seg.update_layout(**_BASE_LAYOUT,
                              title=dict(text="Customer Segments", font=dict(color="#c4b5fd")))
        st.plotly_chart(fig_seg, use_container_width=True)

    with col_rfm2:
        seg_rev = rfm.groupby("Segment")["Monetary"].sum().reset_index().sort_values("Monetary", ascending=False)
        fig_seg2 = go.Figure(go.Bar(
            x=seg_rev["Segment"],
            y=seg_rev["Monetary"],
            marker_color=[segment_colors.get(s, _INDIGO) for s in seg_rev["Segment"]],
            text=seg_rev["Monetary"].apply(lambda v: f"${v:,.0f}"),
            textposition="outside",
        ))
        fig_seg2.update_layout(**_BASE_LAYOUT,
                               title=dict(text="Revenue by Segment", font=dict(color="#c4b5fd")),
                               xaxis=dict(showgrid=False))
        st.plotly_chart(fig_seg2, use_container_width=True)

    # RFM Scatter
    st.markdown("**Recency vs Monetary (bubble = Frequency)**")
    fig_rfm = px.scatter(
        rfm.head(500),   # limit for performance
        x="Recency", y="Monetary",
        color="Segment",
        size="Frequency",
        size_max=25,
        color_discrete_map=segment_colors,
        hover_name=cust_col,
        opacity=0.75,
    )
    fig_rfm.update_layout(**_BASE_LAYOUT,
                          title=dict(text="RFM Scatter — Recency vs Monetary",
                                     font=dict(color="#c4b5fd")),
                          xaxis=dict(title="Recency (days)", showgrid=False),
                          yaxis=dict(title="Monetary (total spend $)", gridcolor="rgba(255,255,255,0.05)"))
    st.plotly_chart(fig_rfm, use_container_width=True)

    # RFM table
    with st.expander("📋 RFM Scores Table (first 100 customers)"):
        display_rfm = rfm.copy()
        display_rfm["Monetary"] = display_rfm["Monetary"].apply(lambda v: f"${v:,.0f}")
        st.dataframe(display_rfm[[cust_col, "Recency", "Frequency", "Monetary", "RFM_Score", "Segment"]].head(100),
                     use_container_width=True, hide_index=True)
