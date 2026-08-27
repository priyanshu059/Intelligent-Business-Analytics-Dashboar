"""
src/insights_engine.py
Rule-based automated insight generation.
Produces a list of Insight objects with type, severity, icon, title, and detail.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import pandas as pd

from .kpi_calculator import KPIResult


# ---------------------------------------------------------------------------
# Public data classes
# ---------------------------------------------------------------------------

@dataclass
class Insight:
    insight_type: str     # "positive" | "warning" | "negative" | "info"
    icon: str
    title: str
    detail: str
    evidence: str = ""


# ---------------------------------------------------------------------------
# Public function
# ---------------------------------------------------------------------------

def generate_insights(
    df: pd.DataFrame,
    kpi: KPIResult,
    col_config: dict,
) -> list[Insight]:
    """
    Generate a ranked list of automated insights from the dataset and KPIs.

    Parameters
    ----------
    df : pd.DataFrame  (filtered, cleaned)
    kpi : KPIResult
    col_config : dict

    Returns
    -------
    list[Insight]  (up to ~12 insights, sorted by importance)
    """
    insights: list[Insight] = []

    rev_col = col_config.get("revenue_col")
    profit_col = col_config.get("profit_col")
    region_col = col_config.get("region_col")
    cat_col = col_config.get("category_col")
    prod_col = col_config.get("product_col")
    cust_col = col_config.get("customer_id_col")

    # ---- 1. Top region ----
    if kpi.top_region and kpi.total_revenue > 0:
        pct = kpi.top_region_revenue / kpi.total_revenue * 100
        insights.append(Insight(
            insight_type="positive",
            icon="🏆",
            title=f"Top Region: {kpi.top_region}",
            detail=f"Contributes {pct:.1f}% of total revenue (${kpi.top_region_revenue:,.0f}).",
            evidence=f"Revenue by region aggregated from {len(df):,} records.",
        ))

    # ---- 2. Top category ----
    if kpi.top_category and kpi.total_revenue > 0:
        pct = kpi.top_category_revenue / kpi.total_revenue * 100
        insights.append(Insight(
            insight_type="positive",
            icon="🏷️",
            title=f"Top Category: {kpi.top_category}",
            detail=f"Accounts for {pct:.1f}% of revenue (${kpi.top_category_revenue:,.0f}).",
            evidence="Grouped revenue by category column.",
        ))

    # ---- 3. Top product ----
    if kpi.top_product and kpi.total_revenue > 0:
        pct = kpi.top_product_revenue / kpi.total_revenue * 100
        insights.append(Insight(
            insight_type="positive",
            icon="📦",
            title=f"Best-Selling Product: {kpi.top_product}",
            detail=f"Generates {pct:.1f}% of total revenue (${kpi.top_product_revenue:,.0f}).",
            evidence="Top product by aggregated revenue.",
        ))

    # ---- 4. MoM Revenue growth ----
    if kpi.revenue_mom_growth_pct is not None:
        if kpi.revenue_mom_growth_pct > 5:
            insights.append(Insight(
                insight_type="positive",
                icon="📈",
                title=f"Revenue Up {kpi.revenue_mom_growth_pct:.1f}% MoM",
                detail="Revenue grew positively compared to the previous month.",
                evidence="Month-over-month comparison of the last two complete months.",
            ))
        elif kpi.revenue_mom_growth_pct < -5:
            insights.append(Insight(
                insight_type="negative",
                icon="📉",
                title=f"Revenue Down {abs(kpi.revenue_mom_growth_pct):.1f}% MoM",
                detail="Revenue declined vs. the previous month. Investigate low-performing segments.",
                evidence="Month-over-month comparison of the last two complete months.",
            ))

    # ---- 5. YoY growth ----
    if kpi.revenue_yoy_growth_pct is not None:
        if kpi.revenue_yoy_growth_pct > 0:
            insights.append(Insight(
                insight_type="positive",
                icon="🗓️",
                title=f"Year-over-Year Growth: +{kpi.revenue_yoy_growth_pct:.1f}%",
                detail="Revenue improved compared to the same period last year.",
                evidence="Annual revenue aggregation across available years.",
            ))
        else:
            insights.append(Insight(
                insight_type="warning",
                icon="⚠️",
                title=f"Year-over-Year Decline: {kpi.revenue_yoy_growth_pct:.1f}%",
                detail="Revenue is lower than the same period last year. Consider reviewing pricing and demand.",
                evidence="Annual revenue aggregation across available years.",
            ))

    # ---- 6. Profit margin alert ----
    if kpi.profit_margin_pct > 0:
        if kpi.profit_margin_pct < 10:
            insights.append(Insight(
                insight_type="negative",
                icon="🚨",
                title=f"Low Profit Margin: {kpi.profit_margin_pct:.1f}%",
                detail="Profit margin is below 10%. Review costs and pricing strategy urgently.",
                evidence=f"Total profit ${kpi.total_profit:,.0f} / Total revenue ${kpi.total_revenue:,.0f}.",
            ))
        elif kpi.profit_margin_pct < 20:
            insights.append(Insight(
                insight_type="warning",
                icon="⚡",
                title=f"Moderate Profit Margin: {kpi.profit_margin_pct:.1f}%",
                detail="Margin is between 10–20%. There's room for improvement.",
                evidence=f"Total profit ${kpi.total_profit:,.0f} / Total revenue ${kpi.total_revenue:,.0f}.",
            ))
        else:
            insights.append(Insight(
                insight_type="positive",
                icon="💚",
                title=f"Healthy Profit Margin: {kpi.profit_margin_pct:.1f}%",
                detail="Margin exceeds 20% — the business is generating strong returns.",
                evidence=f"Total profit ${kpi.total_profit:,.0f} / Total revenue ${kpi.total_revenue:,.0f}.",
            ))

    # ---- 7. Worst-performing region ----
    if kpi.revenue_by_region is not None and len(kpi.revenue_by_region) > 1:
        worst = kpi.revenue_by_region.iloc[-1]
        worst_rev = worst["revenue"]
        pct = worst_rev / kpi.total_revenue * 100 if kpi.total_revenue > 0 else 0
        insights.append(Insight(
            insight_type="warning",
            icon="📍",
            title=f"Lowest Region: {worst['region']}",
            detail=f"Only {pct:.1f}% of revenue (${worst_rev:,.0f}). Consider targeted promotions.",
            evidence="Bottom-ranked region by total revenue.",
        ))

    # ---- 8. Revenue concentration risk ----
    if kpi.revenue_by_region is not None and len(kpi.revenue_by_region) > 1:
        top_pct = kpi.top_region_revenue / kpi.total_revenue * 100 if kpi.total_revenue > 0 else 0
        if top_pct > 60:
            insights.append(Insight(
                insight_type="warning",
                icon="⚖️",
                title="High Revenue Concentration",
                detail=f"{kpi.top_region} generates {top_pct:.0f}% of revenue. "
                       "Diversify to reduce single-region dependency.",
                evidence="Revenue share analysis across all regions.",
            ))

    # ---- 9. Fast-growing product (month-over-month) ----
    if prod_col and rev_col and "year_month" in df.columns:
        _add_fastest_product_insight(df, prod_col, rev_col, insights)

    # ---- 10. Low-selling category ----
    if kpi.revenue_by_category is not None and len(kpi.revenue_by_category) > 1:
        worst_cat = kpi.revenue_by_category.iloc[-1]
        worst_pct = worst_cat["revenue"] / kpi.total_revenue * 100 if kpi.total_revenue > 0 else 0
        if worst_pct < 5:
            insights.append(Insight(
                insight_type="info",
                icon="🔍",
                title=f"Underperforming Category: {worst_cat['category']}",
                detail=f"Only {worst_pct:.1f}% of revenue. Consider repositioning or discontinuing.",
                evidence="Bottom category by total revenue share.",
            ))

    # ---- 11. AOV benchmark ----
    if kpi.average_order_value > 0:
        insights.append(Insight(
            insight_type="info",
            icon="🛒",
            title=f"Average Order Value: ${kpi.average_order_value:,.2f}",
            detail="This is the average revenue per order. Upselling can improve this metric.",
            evidence=f"Total revenue ${kpi.total_revenue:,.0f} / {kpi.total_orders:,} orders.",
        ))

    return insights[:12]   # cap at 12


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _add_fastest_product_insight(
    df: pd.DataFrame,
    prod_col: str,
    rev_col: str,
    insights: list[Insight],
) -> None:
    """Find the product with the highest MoM revenue growth."""
    try:
        months = sorted(df["year_month"].unique())
        if len(months) < 2:
            return
        prev_m, curr_m = months[-2], months[-1]
        prev_df = df[df["year_month"] == prev_m].groupby(prod_col)[rev_col].sum()
        curr_df = df[df["year_month"] == curr_m].groupby(prod_col)[rev_col].sum()
        common = prev_df.index.intersection(curr_df.index)
        if len(common) == 0:
            return
        growth = ((curr_df[common] - prev_df[common]) / prev_df[common].clip(lower=1)) * 100
        fastest = growth.idxmax()
        growth_pct = growth[fastest]
        if growth_pct > 15:
            insights.append(Insight(
                insight_type="positive",
                icon="🚀",
                title=f"Fastest-Growing Product: {fastest}",
                detail=f"Revenue grew +{growth_pct:.1f}% MoM. Consider increasing stock and promotions.",
                evidence=f"Compared {prev_m} vs {curr_m} product-level revenue.",
            ))
    except Exception:
        pass
