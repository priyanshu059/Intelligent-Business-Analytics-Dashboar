"""
src/ai_analyst.py
Gemini-powered AI analyst.
Pattern: Pandas calculates facts → Gemini explains them in plain language.
Works without a key (returns helpful stub message).
Uses the google-genai SDK (google.genai).
"""
from __future__ import annotations

import os
from typing import Optional

import pandas as pd

try:
    from google import genai
    from google.genai import types as genai_types
    _GENAI_AVAILABLE = True
except ImportError:
    _GENAI_AVAILABLE = False


# ---------------------------------------------------------------------------
# Public class
# ---------------------------------------------------------------------------

class AIAnalyst:
    """
    Wraps the Gemini API to answer business questions about a dataset.

    Usage
    -----
    analyst = AIAnalyst(api_key="your_key")
    answer = analyst.answer(question, df, col_config, kpi_summary)
    """

    def __init__(self, api_key: Optional[str] = None):
        self._api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self._client = None
        self._configured = False

        if not _GENAI_AVAILABLE:
            return

        if self._api_key and self._api_key != "your_gemini_api_key_here":
            try:
                self._client = genai.Client(api_key=self._api_key)
                self._configured = True
            except Exception:
                self._configured = False

    @property
    def is_ready(self) -> bool:
        return self._configured and self._client is not None

    def answer(
        self,
        question: str,
        df: pd.DataFrame,
        col_config: dict,
        kpi_summary: str = "",
    ) -> str:
        """
        Answer a business question about the dataset.

        Parameters
        ----------
        question : str
        df : pd.DataFrame (cleaned + filtered)
        col_config : dict
        kpi_summary : str  — pre-formatted KPI text block

        Returns
        -------
        str  — the answer in plain language
        """
        if not self.is_ready:
            return _stub_response(question)

        # Build evidence from Pandas
        evidence = _build_evidence(question, df, col_config)

        prompt = (
            f"## Business Dataset KPIs\n{kpi_summary}\n\n"
            f"## Analytical Evidence\n{evidence}\n\n"
            f"## User Question\n{question}\n\n"
            "Please answer the question in 2–4 sentences using only the evidence above. "
            "Be specific with numbers. End with one actionable recommendation."
        )

        try:
            response = self._client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
                config=genai_types.GenerateContentConfig(
                    temperature=0.3,
                    max_output_tokens=1024,
                    system_instruction=_SYSTEM_PROMPT,
                ),
            )
            return response.text
        except Exception as exc:
            return f"⚠️ Gemini API error: {exc}\n\nPlease check your API key and try again."


# ---------------------------------------------------------------------------
# Evidence builder
# ---------------------------------------------------------------------------

def _build_evidence(question: str, df: pd.DataFrame, col_config: dict) -> str:
    """
    Compute Pandas facts relevant to the user's question.
    Returns a formatted text block (NOT raw data).
    """
    lines = []
    rev_col = col_config.get("revenue_col")
    profit_col = col_config.get("profit_col")
    region_col = col_config.get("region_col")
    cat_col = col_config.get("category_col")
    prod_col = col_config.get("product_col")
    cust_col = col_config.get("customer_id_col")
    q = question.lower()

    # Revenue by region
    if region_col and rev_col and any(kw in q for kw in ["region", "geography", "area", "location"]):
        reg = df.groupby(region_col)[rev_col].sum().sort_values(ascending=False)
        lines.append("Revenue by region (top 5):")
        for r, v in reg.head(5).items():
            lines.append(f"  {r}: ${v:,.0f}")

    # Revenue by category
    if cat_col and rev_col and any(kw in q for kw in ["category", "segment", "type"]):
        cat = df.groupby(cat_col)[rev_col].sum().sort_values(ascending=False)
        lines.append("Revenue by category:")
        for c, v in cat.items():
            lines.append(f"  {c}: ${v:,.0f}")

    # Revenue by product
    if prod_col and rev_col and any(kw in q for kw in ["product", "item", "sku", "best", "worst"]):
        prod = df.groupby(prod_col)[rev_col].sum().sort_values(ascending=False)
        lines.append("Top 10 products by revenue:")
        for p, v in prod.head(10).items():
            lines.append(f"  {p}: ${v:,.0f}")

    # Monthly trend
    if rev_col and "year_month" in df.columns and any(
        kw in q for kw in ["trend", "month", "time", "growth", "decline"]
    ):
        monthly = df.groupby("year_month")[rev_col].sum().sort_index()
        lines.append("Monthly revenue (last 6 months):")
        for m, v in monthly.tail(6).items():
            lines.append(f"  {m}: ${v:,.0f}")

    # Profit
    if profit_col and any(kw in q for kw in ["profit", "margin", "cost"]):
        total_rev = df[rev_col].sum() if rev_col and rev_col in df.columns else 1
        total_profit = df[profit_col].sum()
        margin = total_profit / total_rev * 100 if total_rev > 0 else 0
        lines.append(f"Total profit: ${total_profit:,.0f}")
        lines.append(f"Profit margin: {margin:.2f}%")
        if region_col:
            reg_profit = df.groupby(region_col)[profit_col].sum().sort_values(ascending=False)
            lines.append("Profit by region:")
            for r, v in reg_profit.head(5).items():
                lines.append(f"  {r}: ${v:,.0f}")

    # Customers
    if cust_col and any(kw in q for kw in ["customer", "client", "buyer"]):
        n_cust = df[cust_col].nunique()
        lines.append(f"Unique customers: {n_cust:,}")
        if "year_month" in df.columns:
            monthly_cust = df.groupby("year_month")[cust_col].nunique().sort_index()
            lines.append("Monthly unique customers (last 6):")
            for m, v in monthly_cust.tail(6).items():
                lines.append(f"  {m}: {v:,}")

    # Default: general summary
    if not lines:
        if rev_col and rev_col in df.columns:
            lines.append(f"Total revenue: ${df[rev_col].sum():,.0f}")
            lines.append(f"Data rows: {len(df):,}")
        lines.append("No specific evidence calculated for this question.")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Stub / fallback
# ---------------------------------------------------------------------------

def _stub_response(question: str) -> str:
    return (
        "🔑 **Gemini API key not configured.**\n\n"
        "To enable the AI Analyst:\n"
        "1. Copy `.env.example` to `.env`\n"
        "2. Add your `GEMINI_API_KEY`\n"
        "3. Restart the dashboard\n\n"
        "Or enter your API key directly in the sidebar under **AI Analyst Settings**.\n\n"
        f"*(Your question: \"{question}\")*"
    )


# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """You are a senior business intelligence analyst.
You receive structured evidence calculated from a business dataset using Pandas,
and you answer the user's question in plain, confident language.

Rules:
- Only use the evidence provided. Do not hallucinate numbers.
- Cite specific figures in your answer.
- Be concise: 2–4 sentences per answer.
- End every answer with one concrete, actionable recommendation.
- Avoid jargon. Write for a business manager, not a data scientist.
"""
