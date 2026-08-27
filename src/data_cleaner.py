"""
src/data_cleaner.py
Cleans and transforms a raw DataFrame into an analysis-ready dataset.
Steps:
  1. Drop columns with >80% missing
  2. Standardise column names (lowercase, underscores)
  3. Drop exact duplicate rows
  4. Parse date columns
  5. Coerce numeric columns
  6. Fill remaining NaNs
  7. Strip whitespace from strings
  8. Derive helper columns (year_month, year, quarter)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Public data classes
# ---------------------------------------------------------------------------

@dataclass
class CleaningLog:
    cols_dropped_high_missing: list[str] = field(default_factory=list)
    duplicates_removed: int = 0
    date_cols_parsed: list[str] = field(default_factory=list)
    numeric_cols_coerced: list[str] = field(default_factory=list)
    numeric_fills: dict = field(default_factory=dict)   # col -> fill_value
    string_fills: dict = field(default_factory=dict)    # col -> fill_value
    derived_cols_added: list[str] = field(default_factory=list)
    original_rows: int = 0
    final_rows: int = 0
    original_cols: int = 0
    final_cols: int = 0

    def summary_lines(self) -> list[str]:
        lines = []
        if self.cols_dropped_high_missing:
            lines.append(
                f"🗑️  Dropped {len(self.cols_dropped_high_missing)} column(s) with >80% missing: "
                f"{', '.join(self.cols_dropped_high_missing)}"
            )
        if self.duplicates_removed:
            lines.append(f"🔁  Removed {self.duplicates_removed} duplicate row(s).")
        if self.date_cols_parsed:
            lines.append(f"📅  Parsed date column(s): {', '.join(self.date_cols_parsed)}")
        if self.numeric_cols_coerced:
            lines.append(f"🔢  Coerced to numeric: {', '.join(self.numeric_cols_coerced)}")
        for col, val in self.numeric_fills.items():
            lines.append(f"✏️   Filled '{col}' NaN with median ({val:.4g})")
        for col, val in self.string_fills.items():
            lines.append(f"✏️   Filled '{col}' NaN with '{val}'")
        if self.derived_cols_added:
            lines.append(f"➕  Added derived columns: {', '.join(self.derived_cols_added)}")
        lines.append(
            f"📊  Rows: {self.original_rows} → {self.final_rows}  |  "
            f"Cols: {self.original_cols} → {self.final_cols}"
        )
        return lines


# ---------------------------------------------------------------------------
# Public function
# ---------------------------------------------------------------------------

def clean(df: pd.DataFrame, col_config: dict | None = None) -> tuple[pd.DataFrame, CleaningLog]:
    """
    Clean and transform a raw DataFrame.

    Parameters
    ----------
    df : pd.DataFrame
        Raw data (as-loaded, no prior processing).
    col_config : dict, optional
        Column mapping from the UI.  Keys used here:
        - 'date_col'    → hint for date parsing
        - 'revenue_col' → hint for numeric coercion
        - 'profit_col'  → hint for numeric coercion
        - 'quantity_col'→ hint for numeric coercion

    Returns
    -------
    (cleaned_df, CleaningLog)
    """
    col_config = col_config or {}
    log = CleaningLog(
        original_rows=len(df),
        original_cols=len(df.columns),
    )

    df = df.copy()

    # 1. Drop columns with >80% missing
    thresh = 0.80
    n = len(df)
    drop_cols = [c for c in df.columns if df[c].isna().sum() / max(n, 1) > thresh]
    if drop_cols:
        df.drop(columns=drop_cols, inplace=True)
        log.cols_dropped_high_missing = drop_cols

    # 2. Standardise column names
    df.columns = [_normalise_col(c) for c in df.columns]
    # Update col_config keys to normalised names
    col_config = {k: _normalise_col(v) if isinstance(v, str) else v
                  for k, v in col_config.items()}

    # 3. Remove exact duplicate rows
    before = len(df)
    df.drop_duplicates(inplace=True)
    log.duplicates_removed = before - len(df)

    # 4. Parse date columns
    df, log = _parse_dates(df, col_config, log)

    # 5. Coerce numeric columns (user-hinted + heuristic)
    df, log = _coerce_numerics(df, col_config, log)

    # 6. Strip whitespace from string columns
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype(str).str.strip()
        df[col] = df[col].replace({"nan": np.nan, "None": np.nan, "": np.nan})

    # 7. Fill NaN values
    df, log = _fill_missing(df, col_config, log)

    # 8. Derive helper columns from date col
    df, log = _derive_date_cols(df, col_config, log)

    log.final_rows = len(df)
    log.final_cols = len(df.columns)

    return df, log


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _normalise_col(name: str) -> str:
    """Lowercase, replace spaces and special chars with underscores."""
    name = str(name).strip().lower()
    name = re.sub(r"[^a-z0-9_]", "_", name)
    name = re.sub(r"_+", "_", name)
    return name.strip("_")


def _parse_dates(df: pd.DataFrame, col_config: dict, log: CleaningLog):
    """Parse date columns from hints and heuristics."""
    hint_date = col_config.get("date_col")
    parsed = []

    candidates = []
    if hint_date and hint_date in df.columns:
        candidates.append(hint_date)

    # Heuristic: column names containing 'date', 'time', 'day', 'month', 'year'
    date_keywords = ["date", "time", "created", "updated", "order_date", "ship_date"]
    for col in df.columns:
        if col not in candidates and any(kw in col for kw in date_keywords):
            candidates.append(col)

    for col in candidates:
        try:
            converted = pd.to_datetime(df[col], errors="coerce", infer_datetime_format=True)
            valid_ratio = converted.notna().sum() / max(len(df), 1)
            if valid_ratio > 0.5:
                df[col] = converted
                parsed.append(col)
        except Exception:
            pass

    log.date_cols_parsed = parsed
    return df, log


def _coerce_numerics(df: pd.DataFrame, col_config: dict, log: CleaningLog):
    """Coerce numeric columns from hints and heuristics."""
    hints = [
        col_config.get("revenue_col"),
        col_config.get("profit_col"),
        col_config.get("quantity_col"),
    ]
    hints = [h for h in hints if h and h in df.columns]

    # Heuristic keywords for numeric columns
    numeric_keywords = [
        "sales", "revenue", "profit", "price", "cost", "amount",
        "quantity", "qty", "discount", "margin", "value", "total",
    ]
    coerced = []

    for col in df.select_dtypes(include="object").columns:
        should_coerce = col in hints or any(kw in col for kw in numeric_keywords)
        if not should_coerce:
            # Check if >70% of non-null values look numeric
            non_null = df[col].dropna().astype(str)
            if len(non_null) == 0:
                continue
            numeric_like = non_null.str.replace(r"[$,£€%\s]", "", regex=True).str.match(
                r"^-?\d+(\.\d+)?$"
            ).sum()
            should_coerce = numeric_like / len(non_null) > 0.7

        if should_coerce:
            cleaned = df[col].astype(str).str.replace(r"[$,£€%\s]", "", regex=True)
            converted = pd.to_numeric(cleaned, errors="coerce")
            valid_ratio = converted.notna().sum() / max(len(df), 1)
            if valid_ratio > 0.5:
                df[col] = converted
                coerced.append(col)

    log.numeric_cols_coerced = coerced
    return df, log


def _fill_missing(df: pd.DataFrame, col_config: dict, log: CleaningLog):
    """Fill NaN: median for numerics, 'Unknown' for strings."""
    for col in df.columns:
        if df[col].isna().sum() == 0:
            continue
        if pd.api.types.is_numeric_dtype(df[col]):
            median_val = df[col].median()
            df[col] = df[col].fillna(median_val)
            log.numeric_fills[col] = float(median_val)
        elif pd.api.types.is_datetime64_any_dtype(df[col]):
            pass  # Leave datetime NaT as-is; don't fill
        else:
            df[col] = df[col].fillna("Unknown")
            log.string_fills[col] = "Unknown"
    return df, log


def _derive_date_cols(df: pd.DataFrame, col_config: dict, log: CleaningLog):
    """Add year_month, year, quarter helper columns from the date column."""
    date_col = col_config.get("date_col")
    if not date_col or date_col not in df.columns:
        # Try to find any parsed datetime col
        dt_cols = [
            c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])
        ]
        if not dt_cols:
            return df, log
        date_col = dt_cols[0]

    if not pd.api.types.is_datetime64_any_dtype(df[date_col]):
        return df, log

    added = []
    if "year_month" not in df.columns:
        df["year_month"] = df[date_col].dt.to_period("M").astype(str)
        added.append("year_month")
    if "year" not in df.columns:
        df["year"] = df[date_col].dt.year
        added.append("year")
    if "quarter" not in df.columns:
        df["quarter"] = df[date_col].dt.to_period("Q").astype(str)
        added.append("quarter")
    if "month_name" not in df.columns:
        df["month_name"] = df[date_col].dt.strftime("%b %Y")
        added.append("month_name")

    log.derived_cols_added = added
    return df, log
