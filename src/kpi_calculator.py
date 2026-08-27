"""
src/kpi_calculator.py
Calculates all business KPIs from a cleaned DataFrame.
Returns a typed KPIResult dataclass.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Public data classes
# ---------------------------------------------------------------------------

@dataclass
class KPIResult:
    # Core financials
    total_revenue: float = 0.0
    total_profit: float = 0.0
    profit_margin_pct: float = 0.0
    total_orders: int = 0
    total_customers: int = 0
    average_order_value: float = 0.0
    total_quantity: float = 0.0

    # Period-over-period growth
    revenue_mom_growth_pct: Optional[float] = None   # Month-over-month
    revenue_yoy_growth_pct: Optional[float] = None   # Year-over-year

    # Top performers
    top_region: Optional[str] = None
    top_region_revenue: float = 0.0
    top_category: Optional[str] = None
    top_category_revenue: float = 0.0
    top_product: Optional[str] = None
    top_product_revenue: float = 0.0

    # Date range
    date_min: Optional[str] = None
    date_max: Optional[str] = None
    date_span_days: int = 0

    # Aggregates for charts
    revenue_by_month: Optional[pd.DataFrame] = None
    revenue_by_region: Optional[pd.DataFrame] = None
    revenue_by_category: Optional[pd.DataFrame] = None
    revenue_by_product: Optional[pd.DataFrame] = None


# ---------------------------------------------------------------------------
# Public function
# ---------------------------------------------------------------------------

def calculate_kpis(df: pd.DataFrame, col_config: dict) -> KPIResult:
    """
    Calculate KPIs from a cleaned DataFrame.

    Parameters
    ----------
    df : pd.DataFrame  (cleaned)
    col_config : dict
        Keys:
          date_col, revenue_col, profit_col, order_id_col,
          customer_id_col, region_col, category_col, product_col, quantity_col

    Returns
    -------
    KPIResult
    """
    result = KPIResult()

    rev_col = col_config.get("revenue_col")
    profit_col = col_config.get("profit_col")
    order_col = col_config.get("order_id_col")
    cust_col = col_config.get("customer_id_col")
    region_col = col_config.get("region_col")
    cat_col = col_config.get("category_col")
    prod_col = col_config.get("product_col")
    qty_col = col_config.get("quantity_col")
    date_col = col_config.get("date_col")

    # ---- Revenue ----
    if rev_col and rev_col in df.columns:
        result.total_revenue = float(df[rev_col].sum())
        result.average_order_value = (
            result.total_revenue / max(df[order_col].nunique(), 1)
            if order_col and order_col in df.columns
            else result.total_revenue / max(len(df), 1)
        )

    # ---- Profit ----
    if profit_col and profit_col in df.columns:
        result.total_profit = float(df[profit_col].sum())
        if result.total_revenue > 0:
            result.profit_margin_pct = round(
                result.total_profit / result.total_revenue * 100, 2
            )

    # ---- Orders ----
    if order_col and order_col in df.columns:
        result.total_orders = int(df[order_col].nunique())
    else:
        result.total_orders = len(df)

    # ---- Customers ----
    if cust_col and cust_col in df.columns:
        result.total_customers = int(df[cust_col].nunique())
    else:
        result.total_customers = result.total_orders

    # ---- Quantity ----
    if qty_col and qty_col in df.columns:
        result.total_quantity = float(df[qty_col].sum())

    # ---- Date range ----
    if date_col and date_col in df.columns and pd.api.types.is_datetime64_any_dtype(df[date_col]):
        d_min = df[date_col].min()
        d_max = df[date_col].max()
        result.date_min = str(d_min.date()) if pd.notna(d_min) else None
        result.date_max = str(d_max.date()) if pd.notna(d_max) else None
        if pd.notna(d_min) and pd.notna(d_max):
            result.date_span_days = (d_max - d_min).days

    # ---- Top performers ----
    if rev_col and rev_col in df.columns:
        if region_col and region_col in df.columns:
            reg_df = (
                df.groupby(region_col)[rev_col]
                .sum()
                .sort_values(ascending=False)
            )
            result.revenue_by_region = reg_df.reset_index()
            result.revenue_by_region.columns = ["region", "revenue"]
            if len(reg_df) > 0:
                result.top_region = str(reg_df.index[0])
                result.top_region_revenue = float(reg_df.iloc[0])

        if cat_col and cat_col in df.columns:
            cat_df = (
                df.groupby(cat_col)[rev_col]
                .sum()
                .sort_values(ascending=False)
            )
            result.revenue_by_category = cat_df.reset_index()
            result.revenue_by_category.columns = ["category", "revenue"]
            if len(cat_df) > 0:
                result.top_category = str(cat_df.index[0])
                result.top_category_revenue = float(cat_df.iloc[0])

        if prod_col and prod_col in df.columns:
            prod_df = (
                df.groupby(prod_col)[rev_col]
                .sum()
                .sort_values(ascending=False)
            )
            result.revenue_by_product = prod_df.reset_index()
            result.revenue_by_product.columns = ["product", "revenue"]
            if len(prod_df) > 0:
                result.top_product = str(prod_df.index[0])
                result.top_product_revenue = float(prod_df.iloc[0])

    # ---- Monthly revenue trend ----
    if rev_col and rev_col in df.columns and "year_month" in df.columns:
        monthly = (
            df.groupby("year_month")[rev_col]
            .sum()
            .reset_index()
            .sort_values("year_month")
        )
        monthly.columns = ["year_month", "revenue"]
        result.revenue_by_month = monthly

        # MoM growth (last two months)
        if len(monthly) >= 2:
            prev = monthly.iloc[-2]["revenue"]
            curr = monthly.iloc[-1]["revenue"]
            if prev > 0:
                result.revenue_mom_growth_pct = round((curr - prev) / prev * 100, 2)

        # YoY growth
        if "year" in df.columns and rev_col in df.columns:
            yearly = df.groupby("year")[rev_col].sum().sort_index()
            if len(yearly) >= 2:
                prev_yr = yearly.iloc[-2]
                curr_yr = yearly.iloc[-1]
                if prev_yr > 0:
                    result.revenue_yoy_growth_pct = round(
                        (curr_yr - prev_yr) / prev_yr * 100, 2
                    )

    return result


# ---------------------------------------------------------------------------
# Utility: apply filters to df
# ---------------------------------------------------------------------------

def apply_filters(
    df: pd.DataFrame,
    col_config: dict,
    date_range: tuple | None = None,
    regions: list | None = None,
    categories: list | None = None,
    products: list | None = None,
) -> pd.DataFrame:
    """
    Apply sidebar filter selections to the cleaned DataFrame.

    Parameters
    ----------
    df : pd.DataFrame
    col_config : dict
    date_range : (start_date, end_date) or None
    regions : list of selected region values or None
    categories : list of selected category values or None
    products : list of selected product values or None

    Returns
    -------
    Filtered pd.DataFrame
    """
    mask = pd.Series([True] * len(df), index=df.index)

    date_col = col_config.get("date_col")
    region_col = col_config.get("region_col")
    cat_col = col_config.get("category_col")
    prod_col = col_config.get("product_col")

    if date_range and date_col and date_col in df.columns:
        start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
        mask &= (df[date_col] >= start) & (df[date_col] <= end)

    if regions and region_col and region_col in df.columns:
        mask &= df[region_col].isin(regions)

    if categories and cat_col and cat_col in df.columns:
        mask &= df[cat_col].isin(categories)

    if products and prod_col and prod_col in df.columns:
        mask &= df[prod_col].isin(products)

    return df[mask].copy()
