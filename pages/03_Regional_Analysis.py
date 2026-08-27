"""
pages/03_Regional_Analysis.py
Deep-dive into revenue by region, region comparison table, region drill-down.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from src.kpi_calculator import calculate_kpis, apply_filters
from src.chart_builder import ChartBuilder, _INDIGO, _VIOLET, _CYAN, _EMERALD, _AMBER, _PALETTE, _BASE_LAYOUT

st.set_page_config(page_title="Regional Analysis — BizAnalytics", layout="wide", page_icon="🌍")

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
profit_col = cfg.get("profit_col")
region_col = cfg.get("region_col")

st.title("🌍 Regional Analysis")
st.divider()

if not region_col or region_col not in df.columns:
    st.info("Map a **Region** column to unlock regional analysis.")
    st.stop()

# ---------------------------------------------------------------------------
# KPI by region
# ---------------------------------------------------------------------------
st.subheader("Revenue by Region")
col_l, col_r = st.columns(2)

with col_l:
    if kpi.revenue_by_region is not None:
        fig = ChartBuilder.revenue_by_region(kpi.revenue_by_region)
        st.plotly_chart(fig, use_container_width=True)

with col_r:
    if kpi.revenue_by_region is not None:
        # Pie chart
        fig = px.pie(
            kpi.revenue_by_region,
            names="region", values="revenue",
            color_discrete_sequence=_PALETTE,
            hole=0.4,
        )
        fig.update_layout(**_BASE_LAYOUT,
                          title=dict(text="Revenue Share by Region", font=dict(color="#c4b5fd")))
        st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Profit by region
# ---------------------------------------------------------------------------
if profit_col and profit_col in df.columns:
    st.subheader("Profit by Region")
    reg_profit = df.groupby(region_col)[profit_col].sum().reset_index().sort_values(profit_col, ascending=True)
    reg_profit.columns = ["region", "profit"]
    fig = go.Figure(go.Bar(
        x=reg_profit["profit"],
        y=reg_profit["region"],
        orientation="h",
        marker=dict(color=reg_profit["profit"],
                    colorscale=[[0, _VIOLET], [1, _EMERALD]]),
        text=reg_profit["profit"].apply(lambda v: f"${v:,.0f}"),
        textposition="outside",
    ))
    fig.update_layout(**_BASE_LAYOUT,
                      title=dict(text="Total Profit by Region", font=dict(color="#c4b5fd")))
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Region over time (stacked area)
# ---------------------------------------------------------------------------
if "year_month" in df.columns and rev_col:
    st.subheader("📅 Revenue by Region — Over Time")
    pivot = df.groupby(["year_month", region_col])[rev_col].sum().unstack(fill_value=0)
    pivot = pivot.sort_index()

    fig = go.Figure()
    for i, reg in enumerate(pivot.columns):
        fig.add_trace(go.Scatter(
            x=pivot.index, y=pivot[reg],
            name=reg,
            mode="lines",
            stackgroup="one",
            line=dict(color=_PALETTE[i % len(_PALETTE)], width=1.5),
            fillcolor=f"rgba{tuple(int(_PALETTE[i % len(_PALETTE)].lstrip('#')[j:j+2], 16) for j in (0,2,4)) + (0.3,)}",
        ))
    fig.update_layout(**_BASE_LAYOUT,
                      title=dict(text="Stacked Revenue by Region Over Time", font=dict(color="#c4b5fd")),
                      xaxis=dict(showgrid=False),
                      yaxis=dict(gridcolor="rgba(255,255,255,0.05)"))
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Drill-down: select a region
# ---------------------------------------------------------------------------
st.divider()
st.subheader("🔎 Region Drill-Down")
regions_available = sorted(df[region_col].dropna().unique().tolist())
selected_region = st.selectbox("Select a region", regions_available, key="drill_region")

df_region = df[df[region_col] == selected_region]
kpi_region = calculate_kpis(df_region, cfg)

dc1, dc2, dc3, dc4 = st.columns(4)
dc1.metric("Revenue", f"${kpi_region.total_revenue:,.0f}")
dc2.metric("Orders", f"{kpi_region.total_orders:,}")
dc3.metric("Customers", f"{kpi_region.total_customers:,}")
dc4.metric("Profit Margin", f"{kpi_region.profit_margin_pct:.1f}%")

if kpi_region.revenue_by_category is not None:
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown(f"**Category breakdown — {selected_region}**")
        fig = ChartBuilder.revenue_by_category(kpi_region.revenue_by_category)
        st.plotly_chart(fig, use_container_width=True)
    with col_b:
        if kpi_region.revenue_by_product is not None:
            st.markdown(f"**Top Products — {selected_region}**")
            fig = ChartBuilder.top_products(kpi_region.revenue_by_product, n=6)
            st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Region comparison table
# ---------------------------------------------------------------------------
st.divider()
st.subheader("📊 Region Comparison Table")

agg = {rev_col: "sum"} if rev_col else {}
if profit_col and profit_col in df.columns:
    agg[profit_col] = "sum"
order_col = cfg.get("order_id_col")
cust_col = cfg.get("customer_id_col")

region_table = df.groupby(region_col).agg(**{
    "Revenue": (rev_col, "sum") if rev_col else ("__null__", "count"),
    **( {"Profit": (profit_col, "sum")} if profit_col and profit_col in df.columns else {} ),
    **( {"Orders": (order_col, "nunique")} if order_col and order_col in df.columns else {"Orders": (rev_col, "count")} ),
    **( {"Customers": (cust_col, "nunique")} if cust_col and cust_col in df.columns else {} ),
}).reset_index()

region_table.columns = [region_col] + list(region_table.columns[1:])
if "Revenue" in region_table.columns:
    total_rev = region_table["Revenue"].sum()
    region_table["Share %"] = (region_table["Revenue"] / total_rev * 100).round(1)
    region_table["Revenue"] = region_table["Revenue"].apply(lambda v: f"${v:,.0f}")
if "Profit" in region_table.columns:
    region_table["Profit"] = region_table["Profit"].apply(lambda v: f"${v:,.0f}")

st.dataframe(region_table.sort_values("Share %", ascending=False) if "Share %" in region_table.columns
             else region_table, use_container_width=True, hide_index=True)
