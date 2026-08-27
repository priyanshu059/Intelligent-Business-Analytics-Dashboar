"""
generate_sample_data.py
Generates a realistic synthetic sales dataset with intentional data quality issues.
Run: python generate_sample_data.py
"""
import random
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

random.seed(42)
np.random.seed(42)

# ---- Configuration ----
N_ROWS = 2000
START_DATE = datetime(2022, 1, 1)
END_DATE   = datetime(2024, 12, 31)

REGIONS    = ["North America", "Europe", "Asia Pacific", "Latin America", "Middle East & Africa"]
CATEGORIES = ["Electronics", "Furniture", "Office Supplies", "Clothing", "Food & Beverages"]
PRODUCTS   = {
    "Electronics":      ["Laptop Pro 15", "Wireless Headphones", "Smart Monitor 27",
                         "USB-C Hub", "Bluetooth Speaker", "Webcam HD", "Tablet Air"],
    "Furniture":        ["Standing Desk", "Ergonomic Chair", "Bookshelf Oak",
                         "Filing Cabinet", "Conference Table", "Lounge Sofa"],
    "Office Supplies":  ["Printer Paper A4", "Ballpoint Pens Set", "Sticky Notes Pack",
                         "Whiteboard", "Label Maker", "Stapler Pro"],
    "Clothing":         ["Corporate T-Shirt", "Polo Shirt", "Business Jacket",
                         "Sports Sneakers", "Formal Trousers"],
    "Food & Beverages": ["Organic Coffee Blend", "Green Tea Premium", "Energy Bar Pack",
                         "Protein Powder", "Mineral Water Case"],
}
CUSTOMERS = [f"CUST-{str(i).zfill(4)}" for i in range(1, 401)]

REGION_WEIGHTS = [0.35, 0.28, 0.20, 0.10, 0.07]
CAT_WEIGHTS    = [0.32, 0.22, 0.20, 0.15, 0.11]

BASE_PRICES = {
    "Electronics":      (120, 1800),
    "Furniture":        (80, 950),
    "Office Supplies":  (5, 120),
    "Clothing":         (15, 180),
    "Food & Beverages": (8, 95),
}
MARGIN_RATES = {
    "Electronics":      (0.10, 0.25),
    "Furniture":        (0.20, 0.35),
    "Office Supplies":  (0.30, 0.55),
    "Clothing":         (0.25, 0.50),
    "Food & Beverages": (0.15, 0.40),
}

COUNTRY_MAP = {
    "North America":        "United States",
    "Europe":               "Germany",
    "Asia Pacific":         "Japan",
    "Latin America":        "Brazil",
    "Middle East & Africa": "South Africa",
}


def main():
    # ---- Build rows ----
    rows = []
    for i in range(N_ROWS):
        days_offset = random.randint(0, (END_DATE - START_DATE).days)
        order_date = START_DATE + timedelta(days=days_offset)
        q4_multiplier = 1.4 if order_date.month in (10, 11, 12) else 1.0

        region   = random.choices(REGIONS, weights=REGION_WEIGHTS)[0]
        category = random.choices(CATEGORIES, weights=CAT_WEIGHTS)[0]
        product  = random.choice(PRODUCTS[category])
        customer = random.choice(CUSTOMERS)
        order_id = f"ORD-{str(i + 1).zfill(5)}"

        price_min, price_max = BASE_PRICES[category]
        base_price = random.uniform(price_min, price_max) * q4_multiplier
        quantity   = random.randint(1, 15)
        sales      = round(base_price * quantity, 2)

        m_min, m_max = MARGIN_RATES[category]
        margin_rate = random.uniform(m_min, m_max)
        profit = round(sales * margin_rate, 2)
        discount = round(random.uniform(0, 0.20), 3)

        rows.append({
            "order_id":   order_id,
            "order_date": order_date.strftime("%Y-%m-%d"),
            "customer_id": customer,
            "region":     region,
            "category":   category,
            "product":    product,
            "quantity":   quantity,
            "unit_price": round(base_price, 2),
            "discount":   discount,
            "sales":      sales,
            "profit":     profit,
            "ship_mode":  random.choice(["Standard", "Express", "Same-Day"]),
            "country":    COUNTRY_MAP.get(region, "Unknown"),
        })

    df = pd.DataFrame(rows)

    # ---- Inject intentional data quality issues ----
    for col in ["sales", "profit", "quantity", "region"]:
        idx = np.random.choice(df.index, size=int(N_ROWS * 0.05), replace=False)
        df.loc[idx, col] = np.nan

    dup_idx = np.random.choice(df.index, size=int(N_ROWS * 0.02), replace=False)
    dup_rows = df.loc[dup_idx].copy()
    df = pd.concat([df, dup_rows], ignore_index=True)

    out_idx = np.random.choice(df.index[df["sales"].notna()], size=20, replace=False)
    df.loc[out_idx, "sales"] = df.loc[out_idx, "sales"] * 10

    df = df.sample(frac=1, random_state=42).reset_index(drop=True)

    # ---- Save ----
    out_path = Path(__file__).parent / "sample_data" / "sample_sales.csv"
    out_path.parent.mkdir(exist_ok=True)
    df.to_csv(out_path, index=False)
    print(f"Generated {len(df):,} rows -> {out_path}")


if __name__ == "__main__":
    main()
