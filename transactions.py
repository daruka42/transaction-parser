#!/usr/bin/env python3
"""
transactions_analysis.py

Robust transaction analysis for semicolon-separated bank CSV exports.
Saves CSV summaries and PNG charts and prints actionable saving tips.

Usage:
    python transactions_analysis.py --file transactions.csv --outdir analysis_output

Dependencies:
    pip install pandas matplotlib seaborn
(seaborn optional; script will still run without it)
"""

import argparse
import csv
import os
import re

import pandas as pd
import matplotlib.pyplot as plt

# seaborn is optional (used for nicer heatmap). If not installed, fallback gracefully.
try:
    import seaborn as sns
    SEABORN_AVAILABLE = True
except Exception:
    SEABORN_AVAILABLE = False


# ---------------------- Helpers ----------------------

def detect_columns(df: pd.DataFrame):
    """Return a mapping of likely column indices -> semantic names based on heuristics."""
    cols = {f"col{i}": f"col{i}" for i in range(df.shape[1])}
    heuristics = {
        "account": ["col0"],
        "type": ["col1"],
        "amount": ["col2"],
        "currency": ["col3"],
        "date": ["col4", "col5"],
        "value_date": ["col5", "col4"],
        "merchant": ["col8", "col7", "col9"],
        "details": ["col9", "col8", "col10"],
        "category": ["col12", "col11", "col13"],
    }
    mapping = {}
    for name, candidates in heuristics.items():
        found = None
        for c in candidates:
            if c in cols:
                found = c
                break
        mapping[name] = found
    return mapping


def normalize_text(x):
    if pd.isna(x):
        return ""
    return str(x).strip().upper()


CATEGORY_KEYWORDS = {
    "Groceries": ["LIDL", "TESCO", "SPAR", "PENNY", "ALDI", "CBA", "ROSSMANN"],
    "Utilities / Telecom": ["TELEKOM", "VODAFONE", "T-MOBILE", "EON", "DIGI"],
    "Transport / Fuel": ["MOL", "SHELL", "BP", "TANK", "TAXI"],
    "Online Shopping": ["ALLEGRO", "TEMU", "AMAZON", "EBAY", "PACKETA", "PUMA", "SIMPLEP", "ZOOPLUS"],
    "Bank Fees": ["KÖLTSÉG", "CSOMAGDÍJ", "DÍJ", "KP.FELVÉT", "FELVÉT", "KÁRTYA"],
    "Housing / Loan": ["LAKÁS", "JELZÁLOG", "HITEL", "RENT", "CLICK RENT"],
    "Subscriptions": ["NETFLIX", "SPOTIFY", "APPLE", "GOOGLE", "PLAY", "ELŐFIZETÉS", "SUBSCRIPTION"],
    "Dining / Food": ["ÉTTEREM", "FOOD", "RESTAURANT", "MCDONALD", "PIZZA"],
    "Health / Home": ["GYÓGYSZER", "TIPTOP", "SZONYEG", "SZŐNYEG"],
    "Transfer / Payment": ["TRANSFERWISE", "WISE", "ÁTUTALÁS", "AZONNALI", "NAPKÖZBENI"],
    "Refund": ["ÁRUVISSZAVÉT", "VISSZATÉRÍTÉS"],
}


def infer_category(merchant: str, details: str, existing_category: str):
    """Infer a high-level category using merchant/details text or existing category string."""
    text = (normalize_text(merchant) + " " + normalize_text(details) + " " + normalize_text(existing_category))

    # If existing category is meaningful already (and not the generic 'VÁSÁRLÁS KÁRTYÁVAL'), keep it
    if existing_category and not re.match(r"^\s*$", str(existing_category)):
        ek = normalize_text(existing_category)
        if not ("VÁSÁRLÁS" in ek or "KÁRTYÁVAL" in ek):
            return existing_category

    for cat, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw in text:
                return cat
    return "Other"


def detect_recurring(df: pd.DataFrame, merchant_col: str, amount_col: str, date_col: str):
    """
    Detect recurring charges by (merchant, rounded_amount) that appear in several distinct months.
    Returns a DataFrame listing recurring patterns.
    """
    tmp = df.copy()
    tmp["month"] = tmp[date_col].dt.to_period("M")
    tmp["amt_round"] = tmp[amount_col].round(-2)  # round to nearest 100 HUF

    groups = tmp.groupby([merchant_col, "amt_round"])
    recs = []
    for (merch, amt), g in groups:
        months = g["month"].nunique()
        total_count = len(g)
        if months >= 3 and total_count >= 3:  # seen in >=3 months and >=3 transactions total
            recs.append({
                "merchant": merch,
                "amount_approx": float(amt),
                "months_seen": int(months),
                "transactions": int(total_count),
                "avg_tx_per_month": float(total_count) / months,
            })
    return pd.DataFrame(recs)


# ---------------------- Main analysis ----------------------


def analyze(file_path: str, outdir: str):
    os.makedirs(outdir, exist_ok=True)

    # Read CSV robustly
    df = pd.read_csv(file_path, sep=';', header=None, dtype=str, engine='python', quoting=csv.QUOTE_NONE)

    # Generic column names
    df.columns = [f"col{i}" for i in range(df.shape[1])]

    mapping = detect_columns(df)

    # Choose columns (fall back if heuristic didn't find one)
    amount_col = mapping.get("amount") or "col2"
    date_col = mapping.get("date") or "col4"
    type_col = mapping.get("type") or "col1"
    merchant_col = mapping.get("merchant") or "col8"
    details_col = mapping.get("details") or "col9"
    category_col = mapping.get("category") or "col12"

    # Clean amount column (remove quotes/commas) and convert
    df[amount_col] = pd.to_numeric(
        df[amount_col].astype(str).str.replace('"', '', regex=False).str.replace(',', '', regex=False),
        errors='coerce'
    )

    # Parse date: try YYYYMMDD first, otherwise generic parse
    df[date_col] = pd.to_datetime(df[date_col], format="%Y%m%d", errors='coerce')
    if df[date_col].isna().all():
        df[date_col] = pd.to_datetime(df[date_col], errors='coerce')

    # drop rows missing amount/date
    df = df.dropna(subset=[amount_col, date_col]).copy()

    # semantic columns
    df['is_expense'] = df[amount_col].astype(float) < 0
    df['amount_abs'] = df[amount_col].abs()
    df['date'] = df[date_col]
    df['month'] = df['date'].dt.to_period('M')
    df['weekday'] = df['date'].dt.day_name()

    # Compose merchant/details text to improve matching
    df['merchant_norm'] = df[merchant_col].fillna('').astype(str) + ' ' + df[details_col].fillna('').astype(str)
    df['merchant_norm'] = df['merchant_norm'].apply(lambda x: normalize_text(x))

    # Category inference (bank-provided category is in category_col sometimes)
    df['raw_category'] = df[category_col].fillna('').astype(str)
    df['category_high'] = df.apply(
        lambda r: infer_category(r['merchant_norm'], r[details_col] if details_col in r else '', r['raw_category']),
        axis=1
    )

    # Separate expenses/income
    expenses = df[df['is_expense']].copy()
    income = df[~df['is_expense']].copy()

    # Summaries
    total_income = income['amount_abs'].sum()
    total_expenses = expenses['amount_abs'].sum()
    net = total_income - total_expenses
    savings_rate = (total_income - total_expenses) / total_income if total_income > 0 else None

    # Aggregations
    by_category = expenses.groupby('category_high')['amount_abs'].sum().sort_values(ascending=False)
    by_merchant = expenses.groupby('merchant_norm')['amount_abs'].sum().sort_values(ascending=False)
    by_month = expenses.groupby('month')['amount_abs'].sum().sort_index()

    # Detect recurring charges
    recurring = detect_recurring(expenses, 'merchant_norm', 'amount_abs', 'date')

    # Save CSVs
    by_category.to_csv(os.path.join(outdir, 'spending_by_category.csv'))
    by_merchant.head(200).to_csv(os.path.join(outdir, 'spending_by_merchant_top200.csv'))
    by_month.to_csv(os.path.join(outdir, 'spending_by_month.csv'))
    recurring.to_csv(os.path.join(outdir, 'recurring_charges.csv'), index=False)

    # -------------------- Plots --------------------
    plt.rcParams.update({'figure.max_open_warning': 0})

    # Pie for top categories (others aggregated)
    topN = 8
    top_cats = by_category.head(topN)
    others = by_category.sum() - top_cats.sum()
    if others > 0:
        pie_series = top_cats.append(pd.Series({'Other': others}))
    else:
        pie_series = top_cats

    plt.figure(figsize=(8, 6))
    pie_series.plot(kind='pie', autopct='%1.1f%%', ylabel='')
    plt.title('Spending by Category')
    plt.tight_layout()
    plt.savefig(os.path.join(outdir, 'pie_spending_by_category.png'))
    plt.close()

    # Top merchants bar
    plt.figure(figsize=(12, 6))
    by_merchant.head(20).plot(kind='bar')
    plt.title('Top merchants (by spending)')
    plt.ylabel('HUF')
    plt.tight_layout()
    plt.savefig(os.path.join(outdir, 'bar_top_merchants.png'))
    plt.close()

    # Monthly trend (line)
    if not by_month.empty:
        plt.figure(figsize=(10, 5))
        by_month.plot(kind='line', marker='o')
        plt.title('Monthly spending trend')
        plt.ylabel('HUF')
        plt.tight_layout()
        plt.savefig(os.path.join(outdir, 'line_monthly_spending.png'))
        plt.close()

    # Stacked monthly by top categories
    pivot = expenses.pivot_table(values='amount_abs', index='month', columns='category_high', aggfunc='sum', fill_value=0)
    keep = list(by_category.head(10).index)
    cols_to_keep = [c for c in pivot.columns if c in keep]
    if cols_to_keep:
        pivot[cols_to_keep].plot(kind='bar', stacked=True, figsize=(12, 6))
        plt.title('Monthly spending by top categories')
        plt.ylabel('HUF')
        plt.tight_layout()
        plt.savefig(os.path.join(outdir, 'stacked_monthly_by_category.png'))
        plt.close()

    # Weekday heatmap (if seaborn available)
    if SEABORN_AVAILABLE and not expenses.empty:
        heat = expenses.pivot_table(values='amount_abs', index='weekday', columns='month', aggfunc='sum', fill_value=0)
        weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        heat = heat.reindex([d for d in weekdays if d in heat.index])
        plt.figure(figsize=(12, 6))
        sns.heatmap(heat, cmap='Reds', annot=False)
        plt.title('Spending heatmap: weekday vs month')
        plt.tight_layout()
        plt.savefig(os.path.join(outdir, 'heatmap_weekday_month.png'))
        plt.close()

    # -------------------- Tips & Output --------------------
    print('\n=== Overview ===')
    print(f'Total income: {total_income:,.0f} HUF')
    print(f'Total expenses: {total_expenses:,.0f} HUF')
    print(f'Net (income - expenses): {net:,.0f} HUF')
    if savings_rate is not None:
        print(f'Savings rate: {savings_rate*100:.1f}%')

    print('\nTop spending categories:')
    print(by_category.head(10).to_string())

    print('\nTop merchants:')
    print(by_merchant.head(10).to_string())

    print('\nPotential money leaks (recurring charges) saved to recurring_charges.csv')

    # Suggest quick wins (discretionary categories)
    discretionary_keywords = ['Online Shopping', 'Dining / Food', 'Subscriptions', 'Other']
    discretionary = by_category[by_category.index.isin(discretionary_keywords)]
    if not discretionary.empty:
        total_disc = discretionary.sum()
        save10 = total_disc * 0.10
        save20 = total_disc * 0.20
        print(f'If you cut discretionary spending (these categories) by 10% -> save {save10:,.0f} HUF')
        print(f'If you cut discretionary spending by 20% -> save {save20:,.0f} HUF')

    print(f"\nSaved plots and CSVs to {outdir} (pie, bar, line, stacked charts + csv summaries).")


# ---------------------- CLI ----------------------

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Analyze bank transactions CSV and find spending leaks.')
    parser.add_argument('--file', '-f', required=True, help='Path to semicolon-separated transactions CSV')
    parser.add_argument('--outdir', '-o', default='analysis_output', help='Output directory for charts/CSVs')
    args = parser.parse_args()

    analyze(args.file, args.outdir)
