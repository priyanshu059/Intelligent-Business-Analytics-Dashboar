"""
src/data_validator.py
Performs data quality checks and returns a structured ValidationReport.
Checks: missing values, duplicates, type issues, outliers, overall quality score.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Public data classes
# ---------------------------------------------------------------------------

@dataclass
class ColumnReport:
    name: str
    dtype: str
    missing_count: int
    missing_pct: float
    unique_count: int
    sample_values: list
    outlier_count: int = 0
    has_type_issues: bool = False
    type_issue_detail: str = ""


@dataclass
class ValidationReport:
    total_rows: int
    total_cols: int
    duplicate_count: int
    duplicate_pct: float
    column_reports: list[ColumnReport]
    overall_quality_score: float     # 0–100
    quality_label: str               # Excellent / Good / Fair / Poor
    recommendations: list[str] = field(default_factory=list)

    # Quick accessors
    @property
    def columns_with_missing(self) -> list[ColumnReport]:
        return [c for c in self.column_reports if c.missing_count > 0]

    @property
    def columns_with_outliers(self) -> list[ColumnReport]:
        return [c for c in self.column_reports if c.outlier_count > 0]

    @property
    def total_missing_cells(self) -> int:
        return sum(c.missing_count for c in self.column_reports)


# ---------------------------------------------------------------------------
# Public function
# ---------------------------------------------------------------------------

def validate(df: pd.DataFrame) -> ValidationReport:
    """
    Run comprehensive data quality checks on a DataFrame.

    Parameters
    ----------
    df : pd.DataFrame

    Returns
    -------
    ValidationReport
    """
    n_rows, n_cols = df.shape

    # ---- Duplicates ----
    dup_count = int(df.duplicated().sum())
    dup_pct = (dup_count / n_rows * 100) if n_rows > 0 else 0.0

    # ---- Per-column analysis ----
    col_reports: list[ColumnReport] = []
    for col in df.columns:
        series = df[col]
        missing = int(series.isna().sum())
        missing_pct = (missing / n_rows * 100) if n_rows > 0 else 0.0
        unique = int(series.nunique(dropna=True))
        sample = _safe_sample(series)
        outlier_count = 0
        has_type_issues = False
        type_detail = ""
        dtype_label = _dtype_label(series)

        # Numeric outlier detection (IQR method)
        if pd.api.types.is_numeric_dtype(series):
            outlier_count = _iqr_outliers(series)
        else:
            # Check if a text column actually contains numbers (type issue)
            non_null = series.dropna().astype(str)
            if len(non_null) > 0:
                numeric_like = non_null.str.match(
                    r"^-?\d+(\.\d+)?$"
                ).sum()
                if numeric_like / max(len(non_null), 1) > 0.7:
                    has_type_issues = True
                    type_detail = "Column appears numeric but is stored as text."

        col_reports.append(ColumnReport(
            name=col,
            dtype=dtype_label,
            missing_count=missing,
            missing_pct=round(missing_pct, 2),
            unique_count=unique,
            sample_values=sample,
            outlier_count=outlier_count,
            has_type_issues=has_type_issues,
            type_issue_detail=type_detail,
        ))

    # ---- Overall quality score ----
    score = _calculate_score(n_rows, n_cols, dup_pct, col_reports)
    label = _quality_label(score)

    # ---- Recommendations ----
    recs = _build_recommendations(dup_count, col_reports)

    return ValidationReport(
        total_rows=n_rows,
        total_cols=n_cols,
        duplicate_count=dup_count,
        duplicate_pct=round(dup_pct, 2),
        column_reports=col_reports,
        overall_quality_score=round(score, 1),
        quality_label=label,
        recommendations=recs,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _dtype_label(series: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(series.dtype):
        return "datetime"
    if pd.api.types.is_numeric_dtype(series.dtype):
        return "numeric"
    return "text"


def _safe_sample(series: pd.Series, n: int = 3) -> list:
    non_null = series.dropna()
    if len(non_null) == 0:
        return []
    sample = non_null.sample(min(n, len(non_null)), random_state=42)
    return [str(v) for v in sample.tolist()]


def _iqr_outliers(series: pd.Series) -> int:
    """Count values outside 1.5 × IQR fence."""
    clean = series.dropna()
    if len(clean) < 10:
        return 0
    q1, q3 = clean.quantile(0.25), clean.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return 0
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return int(((clean < lower) | (clean > upper)).sum())


def _calculate_score(
    n_rows: int,
    n_cols: int,
    dup_pct: float,
    col_reports: list[ColumnReport],
) -> float:
    """Heuristic quality score 0–100."""
    score = 100.0
    total_cells = n_rows * n_cols or 1

    # Penalise missing values
    total_missing = sum(r.missing_count for r in col_reports)
    missing_pct_overall = total_missing / total_cells * 100
    score -= min(missing_pct_overall * 1.5, 35)

    # Penalise duplicates
    score -= min(dup_pct * 0.8, 20)

    # Penalise outliers
    total_outliers = sum(r.outlier_count for r in col_reports)
    outlier_pct = total_outliers / (n_rows or 1) * 100
    score -= min(outlier_pct * 0.5, 20)

    # Penalise type issues
    type_issue_cols = sum(1 for r in col_reports if r.has_type_issues)
    score -= type_issue_cols * 5

    return max(0.0, min(100.0, score))


def _quality_label(score: float) -> str:
    if score >= 85:
        return "Excellent"
    if score >= 70:
        return "Good"
    if score >= 50:
        return "Fair"
    return "Poor"


def _build_recommendations(
    dup_count: int, col_reports: list[ColumnReport]
) -> list[str]:
    recs = []
    if dup_count > 0:
        recs.append(f"Remove {dup_count} duplicate row(s) to avoid double-counting in aggregations.")
    for r in col_reports:
        if r.missing_pct > 50:
            recs.append(
                f"Column '{r.name}' has {r.missing_pct:.0f}% missing values — consider dropping it."
            )
        elif r.missing_pct > 10:
            recs.append(
                f"Column '{r.name}' has {r.missing_pct:.0f}% missing values — fill or drop."
            )
        if r.outlier_count > 0:
            recs.append(
                f"Column '{r.name}' has {r.outlier_count} outlier(s) — review before analysis."
            )
        if r.has_type_issues:
            recs.append(f"Column '{r.name}': {r.type_issue_detail}")
    return recs
