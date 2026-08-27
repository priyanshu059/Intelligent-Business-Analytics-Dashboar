"""
src/db_handler.py
Optional SQLite persistence for uploaded datasets and KPI snapshots.
Uses SQLite by default; can be extended to PostgreSQL via DATABASE_URL.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd


_DEFAULT_DB_PATH = Path(__file__).parent.parent / "data" / "analytics.db"


class DBHandler:
    """
    Lightweight SQLite persistence layer.

    Tables
    ------
    uploads        — metadata for each uploaded file
    kpi_snapshots  — KPI values captured per session
    """

    def __init__(self, db_path: Optional[str] = None):
        url = os.getenv("DATABASE_URL", "")
        if url:
            # PostgreSQL — raise informative error if psycopg2 not installed
            raise NotImplementedError(
                "PostgreSQL support requires psycopg2. "
                "Set DATABASE_URL= empty to use SQLite."
            )
        path = Path(db_path) if db_path else _DEFAULT_DB_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        self._path = str(path)
        self._init_db()

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS uploads (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename    TEXT NOT NULL,
                    file_type   TEXT,
                    rows        INTEGER,
                    cols        INTEGER,
                    quality_score REAL,
                    uploaded_at TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS kpi_snapshots (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    upload_id       INTEGER,
                    total_revenue   REAL,
                    total_profit    REAL,
                    profit_margin   REAL,
                    total_orders    INTEGER,
                    total_customers INTEGER,
                    aov             REAL,
                    filters_json    TEXT,
                    captured_at     TEXT,
                    FOREIGN KEY (upload_id) REFERENCES uploads(id)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS cleaned_data (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    upload_id   INTEGER,
                    csv_blob    TEXT,
                    stored_at   TEXT,
                    FOREIGN KEY (upload_id) REFERENCES uploads(id)
                )
            """)

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def save_upload(
        self,
        filename: str,
        file_type: str,
        rows: int,
        cols: int,
        quality_score: float,
    ) -> int:
        """Insert an upload record and return its ID."""
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO uploads (filename, file_type, rows, cols, quality_score, uploaded_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (filename, file_type, rows, cols, quality_score, _now()),
            )
            return cur.lastrowid

    def save_kpi_snapshot(
        self,
        upload_id: int,
        total_revenue: float,
        total_profit: float,
        profit_margin: float,
        total_orders: int,
        total_customers: int,
        aov: float,
        filters: dict | None = None,
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO kpi_snapshots
                  (upload_id, total_revenue, total_profit, profit_margin,
                   total_orders, total_customers, aov, filters_json, captured_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    upload_id,
                    total_revenue,
                    total_profit,
                    profit_margin,
                    total_orders,
                    total_customers,
                    aov,
                    json.dumps(filters or {}),
                    _now(),
                ),
            )

    def save_cleaned_data(self, upload_id: int, df: pd.DataFrame) -> None:
        csv_blob = df.to_csv(index=False)
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO cleaned_data (upload_id, csv_blob, stored_at) VALUES (?, ?, ?)",
                (upload_id, csv_blob, _now()),
            )

    def get_upload_history(self) -> pd.DataFrame:
        with self._conn() as conn:
            return pd.read_sql("SELECT * FROM uploads ORDER BY uploaded_at DESC LIMIT 20", conn)

    def get_kpi_history(self, upload_id: Optional[int] = None) -> pd.DataFrame:
        query = "SELECT * FROM kpi_snapshots ORDER BY captured_at DESC LIMIT 50"
        if upload_id:
            query = (
                f"SELECT * FROM kpi_snapshots WHERE upload_id={upload_id} "
                "ORDER BY captured_at DESC LIMIT 50"
            )
        with self._conn() as conn:
            return pd.read_sql(query, conn)

    def get_cleaned_data(self, upload_id: int) -> Optional[pd.DataFrame]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT csv_blob FROM cleaned_data WHERE upload_id=? ORDER BY id DESC LIMIT 1",
                (upload_id,),
            ).fetchone()
        if row:
            import io
            return pd.read_csv(io.StringIO(row[0]))
        return None


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _now() -> str:
    return datetime.utcnow().isoformat()
