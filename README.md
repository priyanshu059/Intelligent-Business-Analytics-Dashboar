<div align="center">

<img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white"/>
<img src="https://img.shields.io/badge/Streamlit-1.35%2B-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white"/>
<img src="https://img.shields.io/badge/Pandas-2.0%2B-150458?style=for-the-badge&logo=pandas&logoColor=white"/>
<img src="https://img.shields.io/badge/Plotly-5.22%2B-3F4F75?style=for-the-badge&logo=plotly&logoColor=white"/>
<img src="https://img.shields.io/badge/Gemini%20AI-2.0%20Flash-4285F4?style=for-the-badge&logo=google&logoColor=white"/>

# 📊 Intelligent Business Analytics Dashboard

**Transform raw CSV / Excel business data into a clean, interactive, insight-rich analytics dashboard — powered by Python, Pandas, Streamlit, Plotly, and Gemini AI.**

[Live Demo](#quick-start) • [Features](#-features) • [Screenshots](#-screenshots) • [Tech Stack](#-tech-stack) • [Setup](#-setup) • [Project Structure](#-project-structure)

</div>

---

## ✨ Features

### 🔄 Phase 1 — Core MVP
| Feature | Description |
|---|---|
| **File Upload** | Drag & drop CSV or Excel files up to 200 MB. Auto-detects delimiter and encoding. |
| **Smart Column Mapping** | Maps any column naming convention to semantic roles (Date, Revenue, Region …). Auto-suggests based on column name heuristics. |
| **Data Quality Report** | Detects missing values, duplicate rows, type mismatches, and numeric outliers (IQR method). Produces a 0–100 quality score. |
| **8-Step Cleaning Pipeline** | Drops high-missing columns, normalises names, removes duplicates, parses dates, coerces numerics, fills NaN, strips whitespace, and derives date helpers. |
| **KPI Cards** | Revenue, Orders, Customers, AOV, Profit, Profit Margin — with MoM and YoY delta indicators. |
| **Interactive Charts** | Revenue trend, regional bar, category donut, top-products horizontal bar, profit gauge. |
| **Automated Insights** | 11 rule-based insight types — top/worst region, margin warnings, revenue concentration risk, fastest-growing product, and more. |
| **Download Cleaned Data** | Export the cleaned dataset as a CSV with one click. |

### 📊 Phase 2 — Deep Analysis Pages
| Page | Highlights |
|---|---|
| **Sales Trends** | Dual-axis Revenue + Profit, growth % bar chart, YoY grouped bar, revenue heatmap (Region × Month). Granularity switch: Monthly / Weekly / Daily. |
| **Regional Analysis** | Stacked-area over time, region drill-down (KPIs + charts for a single region), comparison table with revenue share %. |
| **Product Analysis** | Treemap (Category → Product), performance scatter (Revenue vs Margin %), slow-movers alert list, full ranked table. |
| **Customer Analysis** | Unique customers over time, AOV & Revenue-per-customer distributions, Repeat vs New monthly breakdown, full **RFM segmentation** (Champions / Loyal / At Risk / Lost). |

### 🤖 Phase 3 — AI Business Analyst
- **Google Gemini 2.0 Flash** powered question answering
- **Evidence-first** design — Pandas computes facts; Gemini only explains them (no hallucinated numbers)
- 8 **suggested question** buttons for instant analysis
- Chat-style history with styled answer bubbles
- Works without an API key (shows Pandas evidence only)

---

## 🖥️ Screenshots

> Upload → Map columns → Run Analysis → Explore insights

| Landing Page | Overview Dashboard |
|---|---|
| Upload your CSV/Excel | KPIs, charts, and automated insights |

---

## 🛠️ Tech Stack

| Technology | Version | Purpose |
|---|---|---|
| **Python** | 3.10+ | Core language |
| **Pandas** | 2.0+ | Data loading, cleaning, aggregation, KPIs |
| **NumPy** | 1.26+ | Numerical operations, outlier detection |
| **Streamlit** | 1.35+ | Web dashboard & file upload interface |
| **Plotly** | 5.22+ | Interactive charts (line, bar, pie, scatter, treemap, heatmap, gauge) |
| **openpyxl** | 3.1+ | Excel file reading |
| **python-dotenv** | 1.0+ | Environment variable management |
| **google-genai** | 1.0+ | Gemini AI Analyst integration |
| **SQLite** | built-in | Optional session persistence |

---

## ⚡ Quick Start

### 1 — Clone the repository

```bash
git clone https://github.com/priyanshu059/Intelligent-Business-Analytics-Dashboar.git
cd Intelligent-Business-Analytics-Dashboar
```

### 2 — Create a virtual environment (recommended)

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### 4 — Generate sample data (optional — bundled)

```bash
python generate_sample_data.py
```

### 5 — Configure AI Analyst (optional)

```bash
cp .env.example .env
# Edit .env and set your Gemini API key:
# GEMINI_API_KEY=AIza...
```

> Get a free Gemini API key at 👉 https://aistudio.google.com/app/apikey

### 6 — Launch the dashboard

```bash
streamlit run app.py
```

Open **http://localhost:8501** in your browser.

### 7 — Try it instantly

Click **🎲 Use Sample Data** in the sidebar → then **🚀 Run Analysis** — no file upload needed.

---

## 📁 Project Structure

```
Intelligent-Business-Analytics-Dashboar/
│
├── app.py                        # Main app — Upload, Column Mapping, Overview
├── requirements.txt              # Python dependencies
├── README.md                     # This file
├── .env.example                  # API key template
├── .gitignore                    # Git ignore rules
├── generate_sample_data.py       # Synthetic dataset generator
│
├── sample_data/
│   └── sample_sales.csv          # 2,040-row demo dataset (with dirty data)
│
├── assets/
│   └── style.css                 # Premium dark-mode design system
│
├── src/                          # Core Python modules
│   ├── __init__.py
│   ├── data_loader.py            # CSV/Excel file reading
│   ├── data_validator.py         # Data quality checks & scoring
│   ├── data_cleaner.py           # 8-step cleaning pipeline
│   ├── kpi_calculator.py         # KPI calculations + filter utility
│   ├── chart_builder.py          # Plotly chart factories
│   ├── insights_engine.py        # Rule-based insight generation
│   ├── ai_analyst.py             # Gemini AI integration
│   └── db_handler.py             # SQLite persistence layer
│
└── pages/                        # Streamlit multi-page navigation
    ├── 01_Overview.py            # Full KPI grid + YoY comparison
    ├── 02_Sales_Trends.py        # Trend analysis + growth charts
    ├── 03_Regional_Analysis.py   # Geographic deep-dive
    ├── 04_Product_Analysis.py    # Product performance matrix
    ├── 05_Customer_Analysis.py   # RFM segmentation
    └── 06_AI_Analyst.py          # Gemini chat interface
```

---

## 📈 Sample Dataset

The included `sample_data/sample_sales.csv` contains **2,040 rows** of realistic synthetic sales data with intentional data quality issues:

| Column | Description |
|---|---|
| `order_id` | Unique order identifier |
| `order_date` | Transaction date (2022–2024) |
| `customer_id` | Customer identifier (400 unique customers) |
| `region` | Geographic region (5 regions) |
| `category` | Product category (5 categories) |
| `product` | Product name |
| `quantity` | Units ordered |
| `unit_price` | Price per unit |
| `discount` | Discount rate (0–20%) |
| `sales` | Total sales amount |
| `profit` | Profit amount |
| `ship_mode` | Shipping method |
| `country` | Country name |

**Injected quality issues (for demo):** 5% missing values, 2% duplicate rows, 20 outlier values (10× normal sales).

---

## 🌐 Deployment

### Streamlit Community Cloud (Free)

1. Push this repository to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Connect your repo → set main file to `app.py`
4. Add `GEMINI_API_KEY` in **Secrets** (Settings → Secrets)
5. Click **Deploy** 🚀

### Render

```bash
# Build command
pip install -r requirements.txt

# Start command
streamlit run app.py --server.port $PORT --server.address 0.0.0.0
```

---

## 🗺️ Roadmap

- [x] Phase 1 — Core MVP (Upload, Clean, KPIs, Charts, Download)
- [x] Phase 2 — Deep Analysis Pages (Trends, Regional, Product, Customer / RFM)
- [x] Phase 3 — Gemini AI Analyst
- [ ] PostgreSQL support for multi-user deployments
- [ ] PDF report export
- [ ] Email scheduled reports
- [ ] Custom dashboard builder (drag-and-drop widgets)

---

## 🤝 Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Commit your changes: `git commit -m 'Add amazing feature'`
4. Push to the branch: `git push origin feature/amazing-feature`
5. Open a Pull Request

---

## 📄 License

This project is open-source and available under the [MIT License](LICENSE).

---

<div align="center">

Built with ❤️ using Python, Streamlit, Plotly & Google Gemini

⭐ **Star this repo** if you found it useful!

</div>
