"""
pages/04_Product_Analysis.py
Top products, category treemap, product performance matrix, slow-movers.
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
from src.chart_builder import ChartBuilder, _INDIGO, _VIOLET, _EMERALD, _AMBER, _RED, _PALETTE, _BASE_LAYOUT

st.set_page_config(page_title="Product Analysis — BizAnalytics", layout="wide", page_icon="📦")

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
prod_col = cfg.get("product_col")
cat_col = cfg.get("category_col")

st.title("📦 Product Analysis")
st.divider()

if not prod_col or prod_col not in df.columns:
    st.info("Map a **Product** column to unlock product analysis.")
    st.stop()

# ---------------------------------------------------------------------------
# Top N products slider
# ---------------------------------------------------------------------------
n_top = st.slider("Show top N products", min_value=5, max_value=30, value=10, step=5, key="prod_n")

col_l, col_r = st.columns([3, 2])

with col_l:
    if kpi.revenue_by_product is not None:
        st.subheader(f"🏆 Top {n_top} Products by Revenue")
        fig = ChartBuilder.top_products(kpi.revenue_by_product, n=n_top)
        st.plotly_chart(fig, use_container_width=True)

with col_r:
    if kpi.revenue_by_category is not None and cat_col:
        st.subheader("🏷️ Revenue by Category")
        fig = ChartBuilder.revenue_by_category(kpi.revenue_by_category)
        st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Treemap: Category → Product
# ---------------------------------------------------------------------------
if cat_col and cat_col in df.columns and rev_col:
    st.subheader("🌲 Category & Product Treemap")
    fig = ChartBuilder.category_treemap(df, cat_col, prod_col, rev_col)
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Product Performance Matrix: Revenue vs Profit Margin
# ---------------------------------------------------------------------------
if profit_col and profit_col in df.columns and rev_col:
    st.subheader("💹 Product Performance Matrix (Revenue vs Profit Margin %)")

    agg_cols = {prod_col: "first", rev_col: "sum", profit_col: "sum"}
    if cat_col and cat_col in df.columns:
        agg_cols[cat_col] = "first"

    prod_matrix = df.groupby(prod_col).agg(
        Revenue=(rev_col, "sum"),
        Profit=(profit_col, "sum"),
    ).reset_index()
    if cat_col and cat_col in df.columns:
        cat_map = df.groupby(prod_col)[cat_col].first()
        prod_matrix["Category"] = prod_matrix[prod_col].map(cat_map)

    prod_matrix["Margin_%"] = (prod_matrix["Profit"] / prod_matrix["Revenue"].clip(lower=0.01) * 100).round(2)
    prod_matrix = prod_matrix[prod_matrix["Revenue"] > 0]

    fig = px.scatter(
        prod_matrix,
        x="Revenue",
        y="Margin_%",
        color="Category" if "Category" in prod_matrix.columns else prod_col,
        size="Revenue",
        size_max=40,
        hover_name=prod_col,
        color_discrete_sequence=_PALETTE,
        labels={"Margin_%": "Profit Margin (%)", "Revenue": "Total Revenue ($)"},
    )
    fig.add_hline(y=20, line_dash="dot", line_color=_EMERALD, opacity=0.5, annotation_text="20% target margin")
    fig.add_hline(y=10, line_dash="dot", line_color=_AMBER, opacity=0.5, annotation_text="10% min margin")
    fig.update_layout(**_BASE_LAYOUT,
                      title=dict(text="Revenue vs Profit Margin per Product",
                                 font=dict(color="#c4b5fd")))
    st.plotly_chart(fig, use_container_width=True)

# ---------------------------------------------------------------------------
# Slow-movers alert
# ---------------------------------------------------------------------------
if rev_col and kpi.revenue_by_product is not None:
    st.subheader("🐢 Slow-Moving Products")
    prod_rev = kpi.revenue_by_product.copy()
    mean_rev = prod_rev["revenue"].mean()
    slow = prod_rev[prod_rev["revenue"] < mean_rev * 0.25].sort_values("revenue")

    if len(slow) > 0:
        st.markdown(
            f"**{len(slow)} products** generate less than 25% of the average product revenue "
            f"(< ${mean_rev * 0.25:,.0f}):"
        )
        slow["revenue"] = slow["revenue"].apply(lambda v: f"${v:,.0f}")
        st.dataframe(slow.rename(columns={"product": "Product", "revenue": "Revenue"}),
                     use_container_width=True, hide_index=True)
    else:
        st.success("✅ No significantly slow-moving products detected.")

# ---------------------------------------------------------------------------
# Full product table
# ---------------------------------------------------------------------------
st.divider()
st.subheader("📋 Full Product Revenue Table")
if kpi.revenue_by_product is not None:
    full = kpi.revenue_by_product.copy()
    full["revenue_fmt"] = full["revenue"].apply(lambda v: f"${v:,.0f}")
    full["share_%"] = (full["revenue"] / full["revenue"].sum() * 100).round(2)
    full["rank"] = range(1, len(full) + 1)
    display = full[["rank", "product", "revenue_fmt", "share_%"]].copy()
    display.columns = ["Rank", "Product", "Revenue", "Share %"]
    st.dataframe(display, use_container_width=True, hide_index=True)
