"""
src/chart_builder.py
Factory class for all Plotly figures used in the dashboard.
All charts use the plotly_dark template with a custom indigo/violet colorscale.
"""
from __future__ import annotations

from typing import Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ---------------------------------------------------------------------------
# Shared design tokens
# ---------------------------------------------------------------------------

_TEMPLATE = "plotly_dark"
_BG = "rgba(0,0,0,0)"          # transparent — blends with page background
_PAPER_BG = "rgba(0,0,0,0)"
_FONT = dict(family="Inter, sans-serif", color="#f1f5f9")

_INDIGO = "#6366f1"
_VIOLET = "#8b5cf6"
_CYAN = "#06b6d4"
_EMERALD = "#10b981"
_AMBER = "#f59e0b"
_RED = "#ef4444"

_PALETTE = [_INDIGO, _VIOLET, _CYAN, _EMERALD, _AMBER, "#ec4899", "#f97316", "#14b8a6"]

_BASE_LAYOUT = dict(
    template=_TEMPLATE,
    plot_bgcolor=_BG,
    paper_bgcolor=_PAPER_BG,
    font=_FONT,
    margin=dict(l=20, r=20, t=50, b=20),
    legend=dict(
        bgcolor="rgba(255,255,255,0.05)",
        bordercolor="rgba(255,255,255,0.1)",
        borderwidth=1,
    ),
)


def _apply_base(fig: go.Figure, title: str = "") -> go.Figure:
    fig.update_layout(**_BASE_LAYOUT, title=dict(text=title, font=dict(size=15, color="#c4b5fd")))
    return fig


# ---------------------------------------------------------------------------
# ChartBuilder class
# ---------------------------------------------------------------------------

class ChartBuilder:
    """All chart factory methods as static methods."""

    # ------------------------------------------------------------------
    # Revenue Trend — Line chart
    # ------------------------------------------------------------------
    @staticmethod
    def revenue_trend(
        df: pd.DataFrame,
        date_col: str,
        revenue_col: str,
        profit_col: Optional[str] = None,
        freq: str = "M",
    ) -> go.Figure:
        """Monthly/weekly/daily revenue (and optionally profit) trend."""
        dfc = df[[date_col, revenue_col]].copy()
        if profit_col and profit_col in df.columns:
            dfc[profit_col] = df[profit_col]

        dfc = dfc.set_index(date_col).sort_index()
        dfc = dfc.resample(freq).sum().reset_index()

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=dfc[date_col], y=dfc[revenue_col],
            name="Revenue", mode="lines+markers",
            line=dict(color=_INDIGO, width=2.5),
            marker=dict(size=5, color=_INDIGO),
            fill="tozeroy",
            fillcolor="rgba(99,102,241,0.08)",
        ))

        if profit_col and profit_col in dfc.columns:
            fig.add_trace(go.Scatter(
                x=dfc[date_col], y=dfc[profit_col],
                name="Profit", mode="lines+markers",
                line=dict(color=_EMERALD, width=2, dash="dot"),
                marker=dict(size=4, color=_EMERALD),
            ))

        # 30-day rolling average
        if freq == "D" and len(dfc) >= 7:
            dfc["rolling"] = dfc[revenue_col].rolling(7).mean()
            fig.add_trace(go.Scatter(
                x=dfc[date_col], y=dfc["rolling"],
                name="7-day Avg", mode="lines",
                line=dict(color=_AMBER, width=1.5, dash="dash"),
            ))

        _apply_base(fig, "📈 Revenue Trend Over Time")
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(gridcolor="rgba(255,255,255,0.05)")
        return fig

    # ------------------------------------------------------------------
    # Revenue by Region — Bar chart
    # ------------------------------------------------------------------
    @staticmethod
    def revenue_by_region(
        region_df: pd.DataFrame,
    ) -> go.Figure:
        """Horizontal bar chart of revenue by region."""
        df_sorted = region_df.sort_values("revenue", ascending=True).tail(15)
        fig = go.Figure(go.Bar(
            x=df_sorted["revenue"],
            y=df_sorted["region"],
            orientation="h",
            marker=dict(
                color=df_sorted["revenue"],
                colorscale=[[0, _VIOLET], [1, _INDIGO]],
                showscale=False,
            ),
            text=df_sorted["revenue"].apply(lambda v: f"${v:,.0f}"),
            textposition="outside",
        ))
        _apply_base(fig, "🌍 Revenue by Region")
        fig.update_yaxes(tickfont=dict(size=11))
        return fig

    # ------------------------------------------------------------------
    # Revenue by Category — Donut chart
    # ------------------------------------------------------------------
    @staticmethod
    def revenue_by_category(category_df: pd.DataFrame) -> go.Figure:
        fig = go.Figure(go.Pie(
            labels=category_df["category"],
            values=category_df["revenue"],
            hole=0.55,
            marker=dict(colors=_PALETTE, line=dict(color="#0a0e1a", width=2)),
            textinfo="label+percent",
            textfont=dict(size=11),
        ))
        fig.update_layout(
            **_BASE_LAYOUT,
            title=dict(text="🏷️ Revenue by Category", font=dict(size=15, color="#c4b5fd")),
            showlegend=True,
            annotations=[dict(
                text="Revenue<br>Split",
                x=0.5, y=0.5, font_size=12, showarrow=False,
                font_color="#94a3b8",
            )],
        )
        return fig

    # ------------------------------------------------------------------
    # Top Products — Horizontal bar
    # ------------------------------------------------------------------
    @staticmethod
    def top_products(product_df: pd.DataFrame, n: int = 10) -> go.Figure:
        top = product_df.sort_values("revenue", ascending=False).head(n)
        top = top.sort_values("revenue", ascending=True)  # flip for horizontal

        colors = [
            f"rgba(99,102,241,{0.5 + 0.5 * i / max(len(top) - 1, 1)})"
            for i in range(len(top))
        ]

        fig = go.Figure(go.Bar(
            x=top["revenue"],
            y=top["product"],
            orientation="h",
            marker=dict(color=colors),
            text=top["revenue"].apply(lambda v: f"${v:,.0f}"),
            textposition="outside",
        ))
        _apply_base(fig, f"🏆 Top {n} Products by Revenue")
        fig.update_layout(height=max(300, n * 40))
        return fig

    # ------------------------------------------------------------------
    # Revenue vs Profit Scatter
    # ------------------------------------------------------------------
    @staticmethod
    def profit_scatter(
        df: pd.DataFrame,
        revenue_col: str,
        profit_col: str,
        group_col: Optional[str] = None,
    ) -> go.Figure:
        plot_df = df[[revenue_col, profit_col]].copy()
        if group_col and group_col in df.columns:
            plot_df["group"] = df[group_col]
        else:
            plot_df["group"] = "All"

        fig = px.scatter(
            plot_df,
            x=revenue_col,
            y=profit_col,
            color="group",
            color_discrete_sequence=_PALETTE,
            opacity=0.75,
            size_max=12,
        )
        _apply_base(fig, "💹 Revenue vs Profit")
        # Add zero-profit reference line
        fig.add_hline(y=0, line_dash="dot", line_color=_RED, opacity=0.5, annotation_text="Break-even")
        return fig

    # ------------------------------------------------------------------
    # Order Value Distribution — Histogram
    # ------------------------------------------------------------------
    @staticmethod
    def order_value_dist(df: pd.DataFrame, revenue_col: str) -> go.Figure:
        fig = go.Figure(go.Histogram(
            x=df[revenue_col],
            nbinsx=40,
            marker=dict(
                color=_INDIGO,
                opacity=0.8,
                line=dict(color=_VIOLET, width=0.5),
            ),
        ))
        _apply_base(fig, "📊 Order Value Distribution")
        fig.update_xaxes(title="Order Value ($)")
        fig.update_yaxes(title="Count", gridcolor="rgba(255,255,255,0.05)")
        return fig

    # ------------------------------------------------------------------
    # Monthly Heatmap — Region × Month
    # ------------------------------------------------------------------
    @staticmethod
    def heatmap_region_month(
        df: pd.DataFrame,
        region_col: str,
        revenue_col: str,
    ) -> go.Figure:
        if "year_month" not in df.columns:
            return _empty_fig("No date column available for heatmap.")

        pivot = (
            df.groupby([region_col, "year_month"])[revenue_col]
            .sum()
            .unstack(fill_value=0)
        )
        # Keep last 12 months
        pivot = pivot[sorted(pivot.columns)[-12:]]

        fig = go.Figure(go.Heatmap(
            z=pivot.values,
            x=pivot.columns.tolist(),
            y=pivot.index.tolist(),
            colorscale=[
                [0, "rgba(99,102,241,0.1)"],
                [0.5, _VIOLET],
                [1, _INDIGO],
            ],
            text=[[f"${v:,.0f}" for v in row] for row in pivot.values],
            texttemplate="%{text}",
            textfont=dict(size=9),
            hoverongaps=False,
        ))
        _apply_base(fig, "🔥 Revenue Heatmap — Region × Month")
        fig.update_layout(height=max(250, len(pivot) * 45))
        return fig

    # ------------------------------------------------------------------
    # YoY Comparison — Grouped bar
    # ------------------------------------------------------------------
    @staticmethod
    def yoy_comparison(
        df: pd.DataFrame,
        revenue_col: str,
    ) -> go.Figure:
        if "year" not in df.columns or "month_name" not in df.columns:
            return _empty_fig("Year/month columns not available.")

        years = sorted(df["year"].dropna().unique())
        months_order = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

        fig = go.Figure()
        colors = [_INDIGO, _VIOLET, _CYAN, _EMERALD]

        for i, yr in enumerate(years[-4:]):  # last 4 years max
            yr_df = df[df["year"] == yr].copy()
            yr_df["month_abbr"] = pd.to_datetime(yr_df["year_month"]).dt.strftime("%b")
            monthly = yr_df.groupby("month_abbr")[revenue_col].sum().reindex(months_order, fill_value=0)
            fig.add_trace(go.Bar(
                name=str(int(yr)),
                x=monthly.index,
                y=monthly.values,
                marker_color=colors[i % len(colors)],
                opacity=0.85,
            ))

        _apply_base(fig, "📅 Year-over-Year Revenue Comparison")
        fig.update_layout(barmode="group")
        return fig

    # ------------------------------------------------------------------
    # Customer trend
    # ------------------------------------------------------------------
    @staticmethod
    def customer_trend(
        df: pd.DataFrame,
        customer_col: str,
    ) -> go.Figure:
        if "year_month" not in df.columns:
            return _empty_fig("No date column for customer trend.")

        monthly = (
            df.groupby("year_month")[customer_col]
            .nunique()
            .reset_index()
            .sort_values("year_month")
        )
        monthly.columns = ["year_month", "customers"]

        fig = go.Figure(go.Scatter(
            x=monthly["year_month"],
            y=monthly["customers"],
            mode="lines+markers",
            line=dict(color=_CYAN, width=2.5),
            marker=dict(size=6, color=_CYAN),
            fill="tozeroy",
            fillcolor="rgba(6,182,212,0.08)",
        ))
        _apply_base(fig, "👥 Unique Customers Over Time")
        return fig

    # ------------------------------------------------------------------
    # Treemap — Category → Product
    # ------------------------------------------------------------------
    @staticmethod
    def category_treemap(
        df: pd.DataFrame,
        category_col: str,
        product_col: str,
        revenue_col: str,
    ) -> go.Figure:
        grouped = (
            df.groupby([category_col, product_col])[revenue_col]
            .sum()
            .reset_index()
        )
        grouped.columns = ["category", "product", "revenue"]
        grouped = grouped[grouped["revenue"] > 0]

        fig = px.treemap(
            grouped,
            path=["category", "product"],
            values="revenue",
            color="revenue",
            color_continuous_scale=[[0, _VIOLET], [1, _INDIGO]],
        )
        _apply_base(fig, "🌲 Revenue Treemap — Category & Product")
        fig.update_traces(textinfo="label+value+percent parent")
        return fig

    # ------------------------------------------------------------------
    # Gauge — Profit Margin
    # ------------------------------------------------------------------
    @staticmethod
    def profit_gauge(margin_pct: float) -> go.Figure:
        color = _EMERALD if margin_pct >= 20 else (_AMBER if margin_pct >= 10 else _RED)
        fig = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=margin_pct,
            number=dict(suffix="%", font=dict(size=32)),
            delta=dict(reference=20, valueformat=".1f", suffix="%"),
            gauge=dict(
                axis=dict(range=[0, 50], tickwidth=1, tickcolor="#475569"),
                bar=dict(color=color),
                bgcolor="rgba(255,255,255,0.05)",
                steps=[
                    dict(range=[0, 10], color="rgba(239,68,68,0.15)"),
                    dict(range=[10, 20], color="rgba(245,158,11,0.15)"),
                    dict(range=[20, 50], color="rgba(16,185,129,0.15)"),
                ],
                threshold=dict(
                    line=dict(color=_AMBER, width=2),
                    thickness=0.75,
                    value=20,
                ),
            ),
            title=dict(text="Profit Margin %", font=dict(size=14, color="#94a3b8")),
        ))
        fig.update_layout(**_BASE_LAYOUT, height=220)
        return fig


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _empty_fig(message: str) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        **_BASE_LAYOUT,
        annotations=[dict(
            text=message,
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False,
            font=dict(size=14, color="#475569"),
        )],
    )
    return fig
