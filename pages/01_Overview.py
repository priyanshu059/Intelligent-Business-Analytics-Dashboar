"""
pages/01_Overview.py
Full KPI overview page with trend sparklines and period-over-period deltas.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from src.kpi_calculator import calculate_kpis, apply_filters
from src.chart_builder import ChartBuilder

st.set_page_config(page_title="Overview — BizAnalytics", layout="wide", page_icon="🏠")

css_path = ROOT / "assets" / "style.css"
if css_path.exists():
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


def _check_state():
    if st.session_state.get("df_clean") is None:
        st.warning("⬅️ Please upload data from the **Home** page first.")
        st.stop()


_check_state()

df_clean = st.session_state["df_clean"]
cfg = st.session_state["col_config"]
filters = st.session_state.get("_filters", {})

df_filtered = apply_filters(
    df_clean, cfg,
    date_range=filters.get("date_range"),
    regions=filters.get("regions"),
    categories=filters.get("categories"),
)

kpi = calculate_kpis(df_filtered, cfg)

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title("🏠 Business Overview")

if kpi.date_min and kpi.date_max:
    st.caption(
        f"Period: **{kpi.date_min}** → **{kpi.date_max}** "
        f"({kpi.date_span_days} days) | Filtered rows: {len(df_filtered):,}"
    )

st.divider()

# ---------------------------------------------------------------------------
# KPI grid — 4 columns
# ---------------------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.metric("💰 Total Revenue", f"${kpi.total_revenue:,.0f}",
              delta=f"{kpi.revenue_mom_growth_pct:+.1f}% MoM" if kpi.revenue_mom_growth_pct else None)
with c2:
    st.metric("📦 Total Orders", f"{kpi.total_orders:,}")
with c3:
    st.metric("👥 Unique Customers", f"{kpi.total_customers:,}")
with c4:
    st.metric("🛒 Avg Order Value", f"${kpi.average_order_value:,.2f}")

c5, c6, c7, c8 = st.columns(4)
with c5:
    st.metric("📈 Total Profit", f"${kpi.total_profit:,.0f}",
              delta=f"{kpi.revenue_yoy_growth_pct:+.1f}% YoY" if kpi.revenue_yoy_growth_pct else None)
with c6:
    st.metric("💹 Profit Margin", f"{kpi.profit_margin_pct:.1f}%")
with c7:
    st.metric("📊 Total Quantity", f"{kpi.total_quantity:,.0f}")
with c8:
    if kpi.top_region:
        st.metric("🏆 Best Region", kpi.top_region, delta=f"${kpi.top_region_revenue:,.0f}")
    elif kpi.top_category:
        st.metric("🏆 Best Category", kpi.top_category)

st.divider()

# ---------------------------------------------------------------------------
# Revenue trend (monthly + yearly overlay)
# ---------------------------------------------------------------------------
if cfg.get("date_col") and cfg["date_col"] in df_filtered.columns and cfg.get("revenue_col"):
    st.subheader("📈 Revenue Trend — Monthly")
    freq_choice = st.radio("Granularity", ["Monthly", "Weekly", "Daily"],
                            horizontal=True, key="overview_freq")
    freq_map = {"Monthly": "M", "Weekly": "W", "Daily": "D"}
    fig = ChartBuilder.revenue_trend(
        df_filtered, cfg["date_col"], cfg["revenue_col"],
        profit_col=cfg.get("profit_col"),
        freq=freq_map[freq_choice],
    )
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# YoY comparison
# ---------------------------------------------------------------------------
if cfg.get("revenue_col") and "year" in df_filtered.columns:
    st.subheader("📅 Year-over-Year Revenue")
    fig = ChartBuilder.yoy_comparison(df_filtered, cfg["revenue_col"])
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Side-by-side: Region + Category
# ---------------------------------------------------------------------------
col_l, col_r = st.columns(2)
with col_l:
    if kpi.revenue_by_region is not None:
        st.subheader("🌍 Revenue by Region")
        fig = ChartBuilder.revenue_by_region(kpi.revenue_by_region)
        st.plotly_chart(fig, use_container_width=True)

with col_r:
    if kpi.revenue_by_category is not None:
        st.subheader("🏷️ Revenue by Category")
        fig = ChartBuilder.revenue_by_category(kpi.revenue_by_category)
        st.plotly_chart(fig, use_container_width=True)
