"""
pages/06_AI_Analyst.py
Gemini-powered AI analyst — ask natural language questions about your business data.
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from src.kpi_calculator import calculate_kpis, apply_filters
from src.ai_analyst import AIAnalyst

st.set_page_config(page_title="AI Analyst — BizAnalytics", layout="wide", page_icon="🤖")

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

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title("🤖 AI Business Analyst")
st.markdown(
    "<p style='color:#94a3b8;'>Ask any business question in plain English. "
    "Powered by Pandas evidence + Google Gemini.</p>",
    unsafe_allow_html=True,
)
st.divider()

# ---------------------------------------------------------------------------
# API key configuration
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("#### 🔑 AI Analyst Settings")
    api_key_input = st.text_input(
        "Gemini API Key",
        type="password",
        placeholder="AIza…",
        help="Get a free key at https://aistudio.google.com/app/apikey",
        key="gemini_key_input",
    )
    st.caption(
        "Or set `GEMINI_API_KEY` in your `.env` file. "
        "Without a key, you'll see Pandas-computed facts only."
    )

# Resolve API key
import os
api_key = api_key_input or os.getenv("GEMINI_API_KEY", "")
analyst = AIAnalyst(api_key=api_key)

if analyst.is_ready:
    st.success("✅ Gemini AI connected and ready.", icon="🤖")
else:
    st.info(
        "🔑 No Gemini API key detected. Enter your key in the sidebar to enable AI explanations. "
        "You can still view Pandas-computed evidence below.",
        icon="ℹ️",
    )

# ---------------------------------------------------------------------------
# KPI summary (always shown)
# ---------------------------------------------------------------------------
kpi_summary = (
    f"Total Revenue: ${kpi.total_revenue:,.0f}\n"
    f"Total Profit: ${kpi.total_profit:,.0f}\n"
    f"Profit Margin: {kpi.profit_margin_pct:.1f}%\n"
    f"Total Orders: {kpi.total_orders:,}\n"
    f"Total Customers: {kpi.total_customers:,}\n"
    f"Average Order Value: ${kpi.average_order_value:,.2f}\n"
    f"Top Region: {kpi.top_region or 'N/A'}\n"
    f"Top Category: {kpi.top_category or 'N/A'}\n"
    f"Top Product: {kpi.top_product or 'N/A'}\n"
    f"MoM Revenue Growth: {kpi.revenue_mom_growth_pct or 'N/A'}%\n"
    f"YoY Revenue Growth: {kpi.revenue_yoy_growth_pct or 'N/A'}%\n"
)

with st.expander("📊 Current KPI Summary (context sent to Gemini)", expanded=False):
    st.code(kpi_summary, language="text")

st.divider()

# ---------------------------------------------------------------------------
# Chat history
# ---------------------------------------------------------------------------
if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = []

# ---------------------------------------------------------------------------
# Suggested questions
# ---------------------------------------------------------------------------
st.subheader("💡 Suggested Questions")
suggestions = [
    "Which region generated the most revenue?",
    "What is the profit margin trend over the last 6 months?",
    "Which product is declining the most in revenue?",
    "What percentage of revenue comes from the top 3 customers?",
    "Which category has the highest profit margin?",
    "What was the month-over-month growth last month?",
    "Which region is underperforming and what could be the reason?",
    "What are the top 5 products by revenue?",
]

cols_sug = st.columns(4)
for i, sug in enumerate(suggestions):
    with cols_sug[i % 4]:
        if st.button(sug, key=f"sug_{i}", use_container_width=True):
            st.session_state["pending_question"] = sug

st.divider()

# ---------------------------------------------------------------------------
# Question input
# ---------------------------------------------------------------------------
st.subheader("❓ Ask a Question")
question = st.text_area(
    "Your question",
    value=st.session_state.pop("pending_question", ""),
    placeholder="e.g. Which region has the best profit margin?",
    height=80,
    key="ai_question_input",
    label_visibility="collapsed",
)

col_ask, col_clear = st.columns([3, 1])
with col_ask:
    ask_clicked = st.button("🔍 Analyse", type="primary", use_container_width=True)
with col_clear:
    if st.button("🗑️ Clear History", use_container_width=True):
        st.session_state["chat_history"] = []
        st.rerun()

# ---------------------------------------------------------------------------
# Process question
# ---------------------------------------------------------------------------
if ask_clicked and question.strip():
    with st.spinner("Analysing…"):
        answer = analyst.answer(question, df, cfg, kpi_summary)

    st.session_state["chat_history"].append({
        "question": question.strip(),
        "answer": answer,
    })

# ---------------------------------------------------------------------------
# Display chat history
# ---------------------------------------------------------------------------
if st.session_state["chat_history"]:
    st.divider()
    st.subheader("💬 Analysis Results")

    for i, entry in enumerate(reversed(st.session_state["chat_history"])):
        # Question bubble
        st.markdown(
            f"""
            <div style="
                background: rgba(99,102,241,0.08);
                border: 1px solid rgba(99,102,241,0.2);
                border-radius: 12px;
                padding: 0.75rem 1rem;
                margin-bottom: 0.5rem;
            ">
                <span style="font-size:0.75rem; color:#6366f1; font-weight:600;">YOU</span><br/>
                <span style="color:#f1f5f9;">{entry['question']}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Answer bubble
        st.markdown(
            f"""
            <div style="
                background: rgba(16,185,129,0.06);
                border: 1px solid rgba(16,185,129,0.15);
                border-left: 3px solid #10b981;
                border-radius: 12px;
                padding: 0.75rem 1rem;
                margin-bottom: 1rem;
            ">
                <span style="font-size:0.75rem; color:#10b981; font-weight:600;">🤖 AI ANALYST</span><br/>
                <span style="color:#e2e8f0; line-height:1.7; white-space:pre-wrap;">{entry['answer']}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
