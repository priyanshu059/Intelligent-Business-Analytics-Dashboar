"""
pages/02_Sales_Trends.py
Deep-dive into sales trends: monthly/weekly/daily, rolling averages, YoY.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from src.kpi_calculator import calculate_kpis, apply_filters
from src.chart_builder import ChartBuilder, _INDIGO, _VIOLET, _CYAN, _EMERALD, _AMBER, _BASE_LAYOUT

st.set_page_config(page_title="Sales Trends — BizAnalytics", layout="wide", page_icon="📈")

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
rev_col = cfg.get("revenue_col")
date_col = cfg.get("date_col")
profit_col = cfg.get("profit_col")

st.title("📈 Sales Trends")
st.caption(f"Analysing {len(df):,} transactions.")
st.divider()

# ---------------------------------------------------------------------------
# Controls
# ---------------------------------------------------------------------------
col_ctrl1, col_ctrl2, col_ctrl3 = st.columns(3)
with col_ctrl1:
    freq_label = st.selectbox("Time Granularity", ["Monthly", "Weekly", "Daily"], key="trend_freq")
freq_map = {"Monthly": "M", "Weekly": "W", "Daily": "D"}
freq = freq_map[freq_label]

# ---------------------------------------------------------------------------
# Main trend chart
# ---------------------------------------------------------------------------
if date_col and date_col in df.columns and rev_col and rev_col in df.columns:
    if pd.api.types.is_datetime64_any_dtype(df[date_col]):
        dfc = df.set_index(date_col).sort_index()
        revenue_series = dfc[rev_col].resample(freq).sum()

        # Build dual-axis figure
        fig = make_subplots(specs=[[{"secondary_y": True}]])

        # Revenue bars
        fig.add_trace(go.Bar(
            x=revenue_series.index, y=revenue_series.values,
            name="Revenue",
            marker=dict(color=[_INDIGO] * len(revenue_series), opacity=0.7),
        ), secondary_y=False)

        # Rolling average
        if len(revenue_series) >= 3:
            window = min(3, len(revenue_series))
            rolling = revenue_series.rolling(window).mean()
            fig.add_trace(go.Scatter(
                x=rolling.index, y=rolling.values,
                name=f"{window}-period Avg",
                line=dict(color=_AMBER, width=2, dash="dash"),
                mode="lines",
            ), secondary_y=False)

        # Profit line (secondary axis)
        if profit_col and profit_col in dfc.columns:
            profit_series = dfc[profit_col].resample(freq).sum()
            fig.add_trace(go.Scatter(
                x=profit_series.index, y=profit_series.values,
                name="Profit",
                line=dict(color=_EMERALD, width=2),
                mode="lines+markers",
                marker=dict(size=4),
            ), secondary_y=True)
            fig.update_yaxes(title_text="Profit ($)", secondary_y=True,
                             gridcolor="rgba(255,255,255,0.03)")

        fig.update_layout(**_BASE_LAYOUT,
                          title=dict(text=f"Revenue & Profit — {freq_label}", font=dict(color="#c4b5fd")),
                          barmode="group",
                          xaxis=dict(showgrid=False))
        fig.update_yaxes(title_text="Revenue ($)", secondary_y=False,
                         gridcolor="rgba(255,255,255,0.05)")
        st.plotly_chart(fig, use_container_width=True)

        # ---- Growth rate chart ----
        if len(revenue_series) >= 2:
            growth = revenue_series.pct_change() * 100
            colors = [_EMERALD if v >= 0 else "#ef4444" for v in growth.values]

            fig2 = go.Figure(go.Bar(
                x=growth.index, y=growth.values,
                marker_color=colors,
                name="Growth %",
                text=[f"{v:+.1f}%" for v in growth.values],
                textposition="outside",
                textfont=dict(size=9),
            ))
            fig2.update_layout(**_BASE_LAYOUT,
                               title=dict(text="Period-over-Period Revenue Growth (%)",
                                          font=dict(color="#c4b5fd")),
                               xaxis=dict(showgrid=False))
            fig2.add_hline(y=0, line_color="rgba(255,255,255,0.2)", line_dash="dot")
            st.plotly_chart(fig2, use_container_width=True)
    else:
        st.warning("Date column is not in datetime format. Ensure the data was cleaned properly.")
else:
    st.info("Map a **Date** and **Revenue** column to view trend charts.")

# ---------------------------------------------------------------------------
# YoY Comparison
# ---------------------------------------------------------------------------
if "year" in df.columns and rev_col:
    st.subheader("📅 Year-over-Year Comparison")
    fig = ChartBuilder.yoy_comparison(df, rev_col)
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Revenue heatmap
# ---------------------------------------------------------------------------
if cfg.get("region_col") and rev_col:
    st.subheader("🔥 Revenue Heatmap — Region × Month")
    fig = ChartBuilder.heatmap_region_month(df, cfg["region_col"], rev_col)
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Summary stats table
# ---------------------------------------------------------------------------
if kpi.revenue_by_month is not None:
    st.subheader("📊 Monthly Revenue Summary")
    monthly = kpi.revenue_by_month.copy()
    monthly["mom_growth_%"] = monthly["revenue"].pct_change() * 100
    monthly["cumulative_revenue"] = monthly["revenue"].cumsum()
    monthly["revenue"] = monthly["revenue"].apply(lambda v: f"${v:,.0f}")
    monthly["cumulative_revenue"] = monthly["cumulative_revenue"].apply(lambda v: f"${v:,.0f}")
    monthly["mom_growth_%"] = monthly["mom_growth_%"].apply(
        lambda v: f"{v:+.1f}%" if pd.notna(v) else "—"
    )
    st.dataframe(monthly, use_container_width=True, hide_index=True)
