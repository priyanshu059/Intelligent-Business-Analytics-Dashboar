"""
app.py
Main Streamlit entry point — Upload, Column Mapping, Data Quality, KPIs, Insights, Download.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------------
# Path setup
# ---------------------------------------------------------------------------
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from src.data_loader import load_file
from src.data_validator import validate
from src.data_cleaner import clean
from src.kpi_calculator import calculate_kpis, apply_filters
from src.chart_builder import ChartBuilder
from src.insights_engine import generate_insights

# ---------------------------------------------------------------------------
# Helpers (defined early so they are available everywhere)
# ---------------------------------------------------------------------------

def _hex_to_rgb(hex_color: str) -> str:
    """Convert #rrggbb to 'r,g,b' string."""
    hex_color = hex_color.lstrip("#")
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    return f"{r},{g},{b}"


# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="BizAnalytics — Intelligent Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://github.com",
        "About": "Intelligent Business Analytics Dashboard v1.0",
    },
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
css_path = ROOT / "assets" / "style.css"
if css_path.exists():
    with open(css_path) as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Session state initialisation
# ---------------------------------------------------------------------------
def _init_state():
    defaults = {
        "df_raw": None,
        "df_clean": None,
        "load_result": None,
        "validation_report": None,
        "cleaning_log": None,
        "col_config": {},
        "upload_id": None,
        "filename": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()

# ---------------------------------------------------------------------------
# Sidebar — Upload & Column Mapping
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        """
        <div style='text-align:center; padding: 1rem 0 0.5rem 0;'>
            <span style='font-size:2rem;'>📊</span><br/>
            <span style='font-size:1.1rem; font-weight:700; background: linear-gradient(135deg,#6366f1,#8b5cf6);
            -webkit-background-clip:text; -webkit-text-fill-color:transparent;'>BizAnalytics</span><br/>
            <span style='font-size:0.72rem; color:#475569;'>Intelligent Business Dashboard</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()

    # ---- File Upload ----
    st.markdown("#### 📁 Upload Data")
    uploaded = st.file_uploader(
        "CSV or Excel file",
        type=["csv", "xlsx", "xls"],
        help="Max 200 MB. CSV or Excel format.",
        label_visibility="collapsed",
    )

    use_sample = st.button("🎲 Use Sample Data", use_container_width=True)

    # ---- Load file ----
    if use_sample or (uploaded is not None and uploaded.name != st.session_state.get("filename")):
        with st.spinner("Reading file…"):
            try:
                if use_sample:
                    sample_path = ROOT / "sample_data" / "sample_sales.csv"
                    if not sample_path.exists():
                        st.error("Sample data not found. Run: `python generate_sample_data.py`")
                        st.stop()
                    import io
                    class _FakeFile:
                        name = "sample_sales.csv"
                        def read(self):
                            return sample_path.read_bytes()
                    load_result = load_file(_FakeFile())
                else:
                    load_result = load_file(uploaded)

                st.session_state["load_result"]  = load_result
                st.session_state["df_raw"]       = load_result.df.copy()
                st.session_state["filename"]     = load_result.filename
                st.session_state["df_clean"]     = None
                st.session_state["col_config"]   = {}
                st.session_state["validation_report"] = None
                st.session_state["cleaning_log"] = None

                for w in load_result.warnings:
                    st.warning(w)
                st.success(f"✅ Loaded **{load_result.original_rows:,}** rows × {load_result.original_cols} cols")
            except ValueError as exc:
                st.error(str(exc))
                st.stop()

    # ---- Column Mapping ----
    if st.session_state["df_raw"] is not None:
        st.divider()
        st.markdown("#### 🗂️ Map Columns")

        cols = ["— not mapped —"] + list(st.session_state["df_raw"].columns)

        def _guess(keywords: list[str]) -> str:
            for c in st.session_state["df_raw"].columns:
                cl = c.lower()
                if any(kw in cl for kw in keywords):
                    return c
            return cols[0]

        def _col_select(label: str, key: str, keywords: list[str], required: bool = False):
            default = _guess(keywords)
            idx = cols.index(default) if default in cols else 0
            tag = " *" if required else ""
            return st.selectbox(
                f"{label}{tag}",
                cols,
                index=idx,
                key=f"map_{key}",
            )

        date_col     = _col_select("📅 Date",        "date",     ["date", "time", "order_date", "created"])
        revenue_col  = _col_select("💰 Revenue/Sales","revenue",  ["sales", "revenue", "amount", "value", "total"], required=True)
        profit_col   = _col_select("📈 Profit",      "profit",   ["profit", "margin", "income"])
        region_col   = _col_select("🌍 Region",      "region",   ["region", "territory", "area", "location"])
        category_col = _col_select("🏷️ Category",    "category", ["category", "segment", "type", "dept"])
        product_col  = _col_select("📦 Product",     "product",  ["product", "item", "sku", "name"])
        order_id_col = _col_select("🔢 Order ID",    "order_id", ["order_id", "order", "id", "transaction"])
        customer_col = _col_select("👤 Customer ID", "customer", ["customer", "client", "user", "buyer"])
        qty_col      = _col_select("📊 Quantity",    "quantity", ["quantity", "qty", "units", "count"])

        def _resolve(val: str) -> str | None:
            return val if val != "— not mapped —" else None

        col_config = {
            "date_col":        _resolve(date_col),
            "revenue_col":     _resolve(revenue_col),
            "profit_col":      _resolve(profit_col),
            "region_col":      _resolve(region_col),
            "category_col":    _resolve(category_col),
            "product_col":     _resolve(product_col),
            "order_id_col":    _resolve(order_id_col),
            "customer_id_col": _resolve(customer_col),
            "quantity_col":    _resolve(qty_col),
        }

        if st.button("🚀 Run Analysis", type="primary", use_container_width=True):
            if not _resolve(revenue_col):
                st.error("Revenue/Sales column is required.")
            else:
                with st.spinner("Validating & cleaning data…"):
                    st.session_state["col_config"] = col_config
                    vr = validate(st.session_state["df_raw"])
                    st.session_state["validation_report"] = vr
                    df_clean, log = clean(st.session_state["df_raw"], col_config)
                    st.session_state["df_clean"]     = df_clean
                    st.session_state["cleaning_log"] = log

        st.divider()

        # ---- Filters (only after analysis run) ----
        if st.session_state["df_clean"] is not None:
            df_clean = st.session_state["df_clean"]
            cfg = st.session_state["col_config"]
            st.markdown("#### 🔍 Filters")

            # Date range
            date_range = None
            if cfg.get("date_col") and cfg["date_col"] in df_clean.columns:
                d_col = cfg["date_col"]
                if pd.api.types.is_datetime64_any_dtype(df_clean[d_col]):
                    d_min = df_clean[d_col].min().date()
                    d_max = df_clean[d_col].max().date()
                    date_range = st.date_input(
                        "Date Range",
                        value=(d_min, d_max),
                        min_value=d_min,
                        max_value=d_max,
                        key="filter_date",
                    )
                    if isinstance(date_range, tuple) and len(date_range) == 2:
                        pass
                    else:
                        date_range = None

            # Region filter
            selected_regions = None
            if cfg.get("region_col") and cfg["region_col"] in df_clean.columns:
                all_regions = sorted(df_clean[cfg["region_col"]].dropna().unique().tolist())
                selected_regions = st.multiselect("Region", all_regions, default=all_regions, key="filter_region")
                if len(selected_regions) == len(all_regions):
                    selected_regions = None   # "all" = no filter

            # Category filter
            selected_cats = None
            if cfg.get("category_col") and cfg["category_col"] in df_clean.columns:
                all_cats = sorted(df_clean[cfg["category_col"]].dropna().unique().tolist())
                selected_cats = st.multiselect("Category", all_cats, default=all_cats, key="filter_cat")
                if len(selected_cats) == len(all_cats):
                    selected_cats = None

            st.session_state["_filters"] = {
                "date_range": date_range,
                "regions": selected_regions,
                "categories": selected_cats,
            }


# ---------------------------------------------------------------------------
# Main content
# ---------------------------------------------------------------------------

st.title("📊 Intelligent Business Analytics Dashboard")

# ---- No data yet ----
if st.session_state["df_raw"] is None:
    st.markdown(
        """
        <div style="
            background: rgba(99,102,241,0.05);
            border: 2px dashed rgba(99,102,241,0.3);
            border-radius: 20px;
            padding: 3rem;
            text-align: center;
            margin-top: 2rem;
        ">
            <div style="font-size: 4rem; margin-bottom: 1rem;">📂</div>
            <h2 style="color: #c4b5fd; margin-bottom: 0.5rem;">Upload Your Business Data</h2>
            <p style="color: #94a3b8; font-size: 1rem; max-width: 500px; margin: 0 auto;">
                Upload a CSV or Excel file — sales, orders, customers, or products.
                The dashboard will automatically clean, analyse, and visualise your data.
            </p>
            <div style="margin-top: 1.5rem; color: #475569; font-size: 0.85rem;">
                Supported formats: <strong style="color:#6366f1;">.csv</strong> &nbsp;•&nbsp;
                <strong style="color:#6366f1;">.xlsx</strong> &nbsp;•&nbsp;
                <strong style="color:#6366f1;">.xls</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.stop()

# ---- Waiting for analysis ----
if st.session_state["df_clean"] is None:
    st.info(
        f"✅ File **{st.session_state['filename']}** loaded. "
        "Map columns in the sidebar and click **Run Analysis** to continue.",
        icon="👈",
    )
    if st.session_state["df_raw"] is not None:
        st.subheader("Raw Data Preview")
        st.dataframe(st.session_state["df_raw"].head(20), use_container_width=True)
    st.stop()

# ---------------------------------------------------------------------------
# Analysis is ready — render dashboard
# ---------------------------------------------------------------------------
df_clean  = st.session_state["df_clean"]
cfg       = st.session_state["col_config"]
vr        = st.session_state["validation_report"]
log       = st.session_state["cleaning_log"]
filters   = st.session_state.get("_filters", {})

# Apply filters
df_filtered = apply_filters(
    df_clean,
    cfg,
    date_range=filters.get("date_range"),
    regions=filters.get("regions"),
    categories=filters.get("categories"),
)

# Calculate KPIs
kpi = calculate_kpis(df_filtered, cfg)

# ---------------------------------------------------------------------------
# Tab layout
# ---------------------------------------------------------------------------
tab_overview, tab_quality, tab_charts, tab_data = st.tabs(
    ["🏠 Overview", "🧹 Data Quality", "📈 Charts", "📋 Data"]
)

# ===========================================================================
# TAB 1 — Overview
# ===========================================================================
with tab_overview:

    # ---- Date range pill ----
    if kpi.date_min and kpi.date_max:
        st.markdown(
            f"<p style='color:#475569; font-size:0.82rem;'>📅 Data period: "
            f"<strong style='color:#94a3b8;'>{kpi.date_min}</strong> → "
            f"<strong style='color:#94a3b8;'>{kpi.date_max}</strong> "
            f"({kpi.date_span_days} days) &nbsp;|&nbsp; "
            f"Showing <strong style='color:#6366f1;'>{len(df_filtered):,}</strong> of "
            f"{len(df_clean):,} rows</p>",
            unsafe_allow_html=True,
        )

    # ---- KPI Cards Row 1 ----
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("💰 Total Revenue", f"${kpi.total_revenue:,.0f}",
                  delta=f"{kpi.revenue_mom_growth_pct:+.1f}% MoM" if kpi.revenue_mom_growth_pct else None)
    with c2:
        st.metric("📦 Total Orders", f"{kpi.total_orders:,}")
    with c3:
        st.metric("👥 Total Customers", f"{kpi.total_customers:,}")
    with c4:
        st.metric("🛒 Avg Order Value", f"${kpi.average_order_value:,.2f}")

    # ---- KPI Cards Row 2 ----
    if kpi.total_profit > 0 or kpi.total_quantity > 0:
        c5, c6, c7, c8 = st.columns(4)
        with c5:
            st.metric("📈 Total Profit", f"${kpi.total_profit:,.0f}",
                      delta=f"{kpi.revenue_yoy_growth_pct:+.1f}% YoY" if kpi.revenue_yoy_growth_pct else None)
        with c6:
            st.metric("💹 Profit Margin", f"{kpi.profit_margin_pct:.1f}%")
        with c7:
            st.metric("📊 Total Quantity", f"{kpi.total_quantity:,.0f}")
        with c8:
            top_label = kpi.top_region or kpi.top_category or "—"
            top_val = kpi.top_region_revenue or kpi.top_category_revenue
            st.metric("🏆 Top Region", top_label, delta=f"${top_val:,.0f}" if top_val else None)

    st.divider()

    # ---- Revenue trend ----
    if kpi.revenue_by_month is not None and cfg.get("date_col") and cfg["date_col"] in df_filtered.columns:
        st.subheader("📈 Revenue Trend")
        fig = ChartBuilder.revenue_trend(
            df_filtered,
            cfg["date_col"],
            cfg["revenue_col"],
            profit_col=cfg.get("profit_col"),
            freq="M",
        )
        st.plotly_chart(fig, use_container_width=True)

    # ---- Two-column charts ----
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

    # ---- Profit gauge + top products ----
    col_g, col_p = st.columns([1, 2])
    with col_g:
        if kpi.profit_margin_pct > 0:
            st.subheader("💹 Profit Gauge")
            fig = ChartBuilder.profit_gauge(kpi.profit_margin_pct)
            st.plotly_chart(fig, use_container_width=True)

    with col_p:
        if kpi.revenue_by_product is not None:
            st.subheader("🏆 Top Products")
            fig = ChartBuilder.top_products(kpi.revenue_by_product, n=8)
            st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # ---- Automated Insights ----
    st.subheader("💡 Automated Insights")
    insights = generate_insights(df_filtered, kpi, cfg)

    if insights:
        cols_ins = st.columns(2)
        for i, insight in enumerate(insights):
            with cols_ins[i % 2]:
                color_map = {
                    "positive": "#10b981",
                    "warning":  "#f59e0b",
                    "negative": "#ef4444",
                    "info":     "#6366f1",
                }
                border_color = color_map.get(insight.insight_type, "#6366f1")
                st.markdown(
                    f"""
                    <div style="
                        background: rgba(255,255,255,0.03);
                        border: 1px solid rgba(255,255,255,0.08);
                        border-left: 3px solid {border_color};
                        border-radius: 12px;
                        padding: 0.85rem 1.1rem;
                        margin-bottom: 0.6rem;
                        transition: all 0.2s ease;
                    ">
                        <div style="font-size:0.95rem; font-weight:600; color:#f1f5f9; margin-bottom:0.25rem;">
                            {insight.icon} {insight.title}
                        </div>
                        <div style="font-size:0.82rem; color:#94a3b8; line-height:1.5;">
                            {insight.detail}
                        </div>
                        <div style="font-size:0.72rem; color:#475569; margin-top:0.25rem; font-style:italic;">
                            {insight.evidence}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
    else:
        st.info("No insights generated yet. Ensure columns are mapped correctly.")

    st.divider()

    # ---- Download cleaned data ----
    st.subheader("⬇️ Download Cleaned Data")
    csv_bytes = df_clean.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="📥 Download Cleaned CSV",
        data=csv_bytes,
        file_name=f"cleaned_{st.session_state['filename'].rsplit('.', 1)[0]}.csv",
        mime="text/csv",
        use_container_width=False,
    )
    st.caption(
        f"Cleaned dataset: {len(df_clean):,} rows × {len(df_clean.columns)} columns. "
        f"Original: {st.session_state['load_result'].original_rows:,} rows."
    )


# ===========================================================================
# TAB 2 — Data Quality
# ===========================================================================
with tab_quality:
    if vr is None:
        st.info("Run the analysis first.")
        st.stop()

    st.subheader("📋 Data Quality Report")

    # Quality score badge
    badge_class = {
        "Excellent": "excellent",
        "Good":      "good",
        "Fair":      "fair",
        "Poor":      "poor",
    }.get(vr.quality_label, "fair")

    score_color = {"Excellent":"#10b981","Good":"#06b6d4","Fair":"#f59e0b","Poor":"#ef4444"}.get(vr.quality_label, "#6366f1")

    st.markdown(
        f"""
        <div style="display:flex; align-items:center; gap:1.5rem; margin-bottom:1rem; flex-wrap:wrap;">
            <div style="background:rgba({_hex_to_rgb(score_color)},0.12); border:1px solid rgba({_hex_to_rgb(score_color)},0.3);
                border-radius:999px; padding:0.4rem 1.2rem; font-weight:700; color:{score_color}; font-size:1.1rem;">
                {vr.quality_label} · {vr.overall_quality_score:.0f}/100
            </div>
            <div style="color:#94a3b8; font-size:0.85rem;">
                {vr.total_rows:,} rows &nbsp;·&nbsp; {vr.total_cols} columns &nbsp;·&nbsp;
                {vr.duplicate_count} duplicates ({vr.duplicate_pct:.1f}%) &nbsp;·&nbsp;
                {vr.total_missing_cells:,} missing cells
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.progress(int(vr.overall_quality_score) / 100)

    # Recommendations
    if vr.recommendations:
        st.markdown("**Recommendations:**")
        for rec in vr.recommendations[:8]:
            st.markdown(f"- {rec}")

    st.divider()

    # Cleaning log
    if log:
        with st.expander("🧹 Cleaning Log", expanded=True):
            for line in log.summary_lines():
                st.markdown(f"- {line}")

    st.divider()

    # Per-column table
    st.subheader("Column Analysis")
    col_data = []
    for cr in vr.column_reports:
        col_data.append({
            "Column":        cr.name,
            "Type":          cr.dtype,
            "Missing":       f"{cr.missing_count:,} ({cr.missing_pct:.1f}%)",
            "Unique Values": f"{cr.unique_count:,}",
            "Outliers":      cr.outlier_count,
            "Type Issues":   "⚠️ " + cr.type_issue_detail if cr.has_type_issues else "✅",
            "Sample Values": ", ".join(cr.sample_values[:2]),
        })
    st.dataframe(pd.DataFrame(col_data), use_container_width=True, hide_index=True)


# ===========================================================================
# TAB 3 — Charts
# ===========================================================================
with tab_charts:
    st.subheader("📈 Advanced Charts")

    chart_c1, chart_c2 = st.columns(2)

    with chart_c1:
        # Order value distribution
        if cfg.get("revenue_col") and cfg["revenue_col"] in df_filtered.columns:
            st.markdown("**Order Value Distribution**")
            fig = ChartBuilder.order_value_dist(df_filtered, cfg["revenue_col"])
            st.plotly_chart(fig, use_container_width=True)

    with chart_c2:
        # Profit scatter
        if cfg.get("revenue_col") and cfg.get("profit_col") and cfg["profit_col"] in df_filtered.columns:
            st.markdown("**Revenue vs Profit**")
            fig = ChartBuilder.profit_scatter(
                df_filtered,
                cfg["revenue_col"],
                cfg["profit_col"],
                group_col=cfg.get("category_col"),
            )
            st.plotly_chart(fig, use_container_width=True)

    # Heatmap
    if cfg.get("region_col") and cfg.get("revenue_col"):
        st.markdown("**Revenue Heatmap — Region × Month**")
        fig = ChartBuilder.heatmap_region_month(df_filtered, cfg["region_col"], cfg["revenue_col"])
        st.plotly_chart(fig, use_container_width=True)

    # YoY comparison
    if cfg.get("revenue_col") and "year" in df_filtered.columns:
        st.markdown("**Year-over-Year Comparison**")
        fig = ChartBuilder.yoy_comparison(df_filtered, cfg["revenue_col"])
        st.plotly_chart(fig, use_container_width=True)

    # Treemap
    if cfg.get("category_col") and cfg.get("product_col") and cfg.get("revenue_col"):
        st.markdown("**Category & Product Treemap**")
        fig = ChartBuilder.category_treemap(
            df_filtered,
            cfg["category_col"],
            cfg["product_col"],
            cfg["revenue_col"],
        )
        st.plotly_chart(fig, use_container_width=True)


# ===========================================================================
# TAB 4 — Raw/Cleaned Data
# ===========================================================================
with tab_data:
    st.subheader("📋 Cleaned Dataset Preview")
    st.caption(f"Showing {min(500, len(df_filtered)):,} of {len(df_filtered):,} filtered rows.")
    st.dataframe(df_filtered.head(500), use_container_width=True)

    st.subheader("📊 Statistical Summary")
    numeric_cols = df_filtered.select_dtypes(include="number")
    if not numeric_cols.empty:
        desc = numeric_cols.describe().round(2)
        st.dataframe(desc, use_container_width=True)



