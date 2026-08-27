"""
src/data_loader.py
Handles reading CSV and Excel files into a Pandas DataFrame.
Supports automatic delimiter and encoding detection for CSV files.
"""
from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Optional

import pandas as pd


# ---------------------------------------------------------------------------
# Public data classes
# ---------------------------------------------------------------------------

@dataclass
class LoadResult:
    df: pd.DataFrame
    filename: str
    file_type: str           # "csv" | "excel"
    original_rows: int
    original_cols: int
    column_dtypes: dict      # col_name -> str dtype label
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Public function
# ---------------------------------------------------------------------------

def load_file(uploaded_file) -> LoadResult:
    """
    Read an uploaded Streamlit file object into a pandas DataFrame.

    Parameters
    ----------
    uploaded_file : streamlit.runtime.uploaded_file_manager.UploadedFile

    Returns
    -------
    LoadResult

    Raises
    ------
    ValueError  if the file format is not supported or the file is empty.
    """
    name: str = uploaded_file.name.lower()
    warnings: list[str] = []

    # ---- Guard: file size < 200 MB ----
    raw_bytes = uploaded_file.read()
    size_mb = len(raw_bytes) / (1024 ** 2)
    if size_mb > 200:
        raise ValueError(
            f"File size {size_mb:.1f} MB exceeds the 200 MB limit. "
            "Please upload a smaller file or filter the data before uploading."
        )

    buf = io.BytesIO(raw_bytes)

    # ---- Dispatch by extension ----
    if name.endswith(".csv"):
        df, file_type = _read_csv(buf, warnings)
    elif name.endswith((".xlsx", ".xls")):
        df, file_type = _read_excel(buf, warnings)
    else:
        raise ValueError(
            "Unsupported file format. Please upload a CSV (.csv) or "
            "Excel (.xlsx / .xls) file."
        )

    if df.empty:
        raise ValueError("The uploaded file appears to be empty.")

    # Strip leading/trailing whitespace from column names
    df.columns = [str(c).strip() for c in df.columns]

    # Build dtype summary
    dtype_map = {col: _friendly_dtype(df[col]) for col in df.columns}

    return LoadResult(
        df=df,
        filename=uploaded_file.name,
        file_type=file_type,
        original_rows=len(df),
        original_cols=len(df.columns),
        column_dtypes=dtype_map,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _read_csv(buf: io.BytesIO, warnings: list[str]):
    """Try multiple encodings and delimiters to read a CSV robustly."""
    encodings = ["utf-8", "utf-8-sig", "latin-1", "cp1252"]
    delimiters = [",", ";", "\t", "|"]

    for encoding in encodings:
        try:
            buf.seek(0)
            text = buf.read().decode(encoding)
            break
        except (UnicodeDecodeError, LookupError):
            continue
    else:
        raise ValueError(
            "Could not decode the CSV file. Try saving it as UTF-8 first."
        )

    # Sniff delimiter
    detected_delim = ","
    for delim in delimiters:
        if text.count(delim) > text.count(",") * 0.5:
            detected_delim = delim
            break

    try:
        df = pd.read_csv(io.StringIO(text), sep=detected_delim, low_memory=False)
    except Exception as exc:
        raise ValueError(f"Failed to parse CSV: {exc}") from exc

    if len(df.columns) <= 1 and detected_delim == ",":
        # Possibly wrong delimiter — try auto-sniff
        try:
            df = pd.read_csv(io.StringIO(text), sep=None, engine="python", low_memory=False)
            warnings.append("Delimiter was auto-detected. If columns look wrong, check your file.")
        except Exception:
            pass

    return df, "csv"


def _read_excel(buf: io.BytesIO, warnings: list[str]):
    """Read the first sheet of an Excel workbook."""
    buf.seek(0)
    try:
        xl = pd.ExcelFile(buf, engine="openpyxl")
        sheets = xl.sheet_names
        if len(sheets) > 1:
            warnings.append(
                f"Excel file has {len(sheets)} sheets. Reading the first sheet: '{sheets[0]}'."
            )
        df = xl.parse(sheets[0])
    except Exception as exc:
        raise ValueError(f"Failed to read Excel file: {exc}") from exc

    return df, "excel"


def _friendly_dtype(series: pd.Series) -> str:
    """Return a human-friendly dtype label."""
    dtype = series.dtype
    if pd.api.types.is_datetime64_any_dtype(dtype):
        return "datetime"
    if pd.api.types.is_numeric_dtype(dtype):
        if pd.api.types.is_integer_dtype(dtype):
            return "integer"
        return "float"
    if pd.api.types.is_bool_dtype(dtype):
        return "boolean"
    return "text"
