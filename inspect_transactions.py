#!/usr/bin/env python3
"""
transactions_analysis.py - robust analyzer that can use a mapping_suggestion.json.

Usage:
    python transactions_analysis.py --file transactions.csv --outdir analysis_output --mapping inspect_output/mapping_suggestion.json

If --mapping is not provided, the script will attempt to autodetect columns heuristically.
"""

import argparse
import csv
import json
import os
import re
from typing import Any

import pandas as pd
import matplotlib.pyplot as plt

try:
    import seaborn as sns
    SEABORN_AVAILABLE = True
except Exception:
    SEABORN_AVAILABLE = False


def read_csv_robust(path):
    """Read a semicolon-separated CSV, lenient about quoting/empty columns."""
    # try a couple of options for robustness
    try:
        return pd.read_csv(path, sep=';', header=None, dtype=str, engine='python')
    except Exception:
        # fallback with no quoting
        return pd.read_csv(path, sep=';', header=None, dtype=str, engine='python', quoting=csv.QUOTE_NONE)


def colref(x):
    """Given mapping value (maybe int or str), return column name like 'col5' or the literal name if non-col.*"""
    if x is None:
        return None
    if isinstance(x, int):
        return f"col{x}"
    if isinstance(x, str):
        x_strip = x.strip()
        if x_strip.isdigit():
            return f"col{int(x_strip)}"
        # if already like 'col5' return as-is
        if re.fullmatch(r'col\d+', x_strip):
            return x_strip
        # otherwise assume the value is an actual header name
        return x_strip
    return None


def parse_date_column(series: pd.Series) -> pd.Series:
    """Try several formats then fallback to pandas parser. Return datetime Series (na for failed)."""
    s = series.astype(str).str.strip().replace('', pd.NA)
    # common formats to try
    formats = ["%Y%m%d", "%Y.%m.%d %H:%M", "%Y.%m.%d", "%d.%m.%Y", "%Y-%m-%d"]
    for fmt in formats:
        try:
            parsed = pd.to_datetime(s, format=fmt, errors='coerce')
            # accept if a reasonable number parsed
            if parsed.notna().sum() >= max(1, int(0.2 * len(parsed))):
                return parsed
        except Exception:
            pass
    # final fallback
    return pd.to_datetime(s, errors='coerce', dayfirst=True)


def infer_category(merchant: str, details: str, raw_cat: str) -> str:
    """Lightweight category inference (keeps simple and extendable)."""
    text = " ".join([str(merchant or ""), str(details or ""), str(raw_cat or "")]).upper()
    # quick checks
    if any(k in text for k in ["LIDL", "TESCO", "SPAR", "ALDI"]):
        return "Groceries"
    if any(k in text for k in ["TELEKOM", "DIGI", "VODAFONE", "T-MOBILE"]):
        return "Utilities / Telecom"
    if any(k in text for k in ["MOL", "SHELL", "BP", "TANKI", "TANK", "TAXI"]):
        return "Transport / Fuel"
    if any(k in text for k in ["ALLEGRO", "TEMU", "AMAZON", "PACKETA", "PUMA", "ZOOPLUS"]):
        return "Online Shopping"
    if any(k in text for k in ["CSOMAGDÍJ", "KÖLTSÉG", "DÍJ", "KP.FELVÉT"]):
        return "Bank Fees"
    if any(k in text for k in ["LAKÁS", "JELZÁLOG", "HITEL", "RENT"]):
        return "Housing / Loan"
    if any(k in text for k in ["NETFLIX", "SPOTIFY", "APPLE", "ELŐFIZETÉS"]):
        return "Subscriptions"
    if any(k in text for k in ["ÁRUVISSZAVÉT", "VISSZATÉRÍTÉS"]):
        return "Refund"
    return "Other"


def analyze(file_path: str, outdir: str, mapping_file: str = None):
    os.makedirs(outdir, exist_ok=True)
    df = read_csv_robust(file_path)
    df.columns = [f"col{i}" for i in range(df.shape[1])]

    # load mapping if provided
    mapping = {}
    if mapping_file:
        try:
            with open(mapping_file, 'r', encoding='utf8') as f:
                mapping = json.load(f)
        except Exception as e:
            print("Warning: couldn't load mapping file:", e)
            mapping = {}

    # translate mapping values to column names
    amount_col = colref(mapping.get("amount")) or "col2"
    date_col = colref(mapping.get("date")) or "col4"
    type_col = colref(mapping.get("type")) or "col1"
    merchant_col = colref(mapping.get("merchant")) or "col8"
    details_col = colref(mapping.get("details")) or "col9"
    category_col = colref(mapping.get("category")) or None

    print("Using columns:")
    print(f"  amount_col = {amount_col}")
    print(f"  date_col   = {date_col}")
    print(f"  type_col   = {type_col}")
    print(f"  merchant_col = {merchant_col}")
    print(f"  details_col  = {details_col}")
    print(f"  category_col = {category_col}")

    # attempt to coerce amount -> numeric (strip quotes/commas)
    df[amount_col] = pd.to_numeric(
        df[amount_col].astype(str).str.replace('"', '', regex=False).str.replace(',', '', regex=False),
        errors='coerce'
    )

    # parse date using robust function
    df[date_col] = parse_date_column(df[date_col])

    # drop rows that have no amount or no date
    before_n = len(df)
    df = df.dropna(subset=[amount_col, date_col]).copy()
    after_n = len(df)
    print(f"Dropped {before_n - after_n} rows that had no parsable amount or date.")

    # semantic columns
    df['is_expense'] = df[amount_col].astype(float) < 0
    df['amount_abs'] = df[amount_col].abs()
    df['date'] = df[date_col]
    df['month'] = df['date'].dt.to_period('M')
    df['weekday'] = df['date'].dt.day_name()

    # normalized merchant/details text
    df['merchant_norm'] = (df[merchant_col].fillna('').astype(str) + ' ' + df[details_col].fillna('').astype(str)).str.strip()
    df['merchant_norm_up'] = df['merchant_norm'].str.upper()

    # raw category (if any)
    if category_col and category_col in df:
        df['raw_category'] = df[category_col].fillna('').astype(str)
    else:
        df['raw_category'] = ''

    # infer high-level category
    df['category_high'] = df.apply(lambda r: infer_category(r['merchant_norm_up'], r['raw_category'], r['raw_category']), axis=1)

    # split expenses/income
    expenses = df[df['is_expense']].copy()
    income = df[~df['is_expense']].copy()

    total_income = income['amount_abs'].sum()
    total_expenses = expenses['amount_abs'].sum()
    net = total_income - total_expenses
    savings_rate = (total_income - total_expenses) / total_income if total_income > 0 else None

    # Aggregations
    by_category = expenses.groupby('category_high')['amount_abs'].sum().sort_values(ascending=False)
    by_merchant = expenses.groupby('merchant_norm')['amount_abs'].sum().sort_values(ascending=False)
    by_month = expenses.groupby('month')['amount_abs'].sum().sort_index()

    # recurring detection (simple: merchant + rounded amount seen in 3+ months)
    tmp = expenses.copy()
    tmp['amt_round'] = tmp['amount_abs'].round(-2)
    recurring = tmp.groupby(['merchant_norm', 'amt_round']).agg(
        months_seen=('month', lambda s: s.nunique()),
        tx_count=('amount_abs', 'size'),
        total=('amount_abs', 'sum')
    ).reset_index()
    recurring = recurring[(recurring['months_seen'] >= 3) & (recurring['tx_count'] >= 3)].sort_values('total', ascending=False)

    # Save CSV summaries
    by_category.to_csv(os.path.join(outdir, 'spending_by_category.csv'))
    by_merchant.head(500).to_csv(os.path.join(outdir, 'spending_by_merchant_top500.csv'))
    by_month.to_csv(os.path.join(outdir, 'spending_by_month.csv'))
    recurring.to_csv(os.path.join(outdir, 'recurring_charges.csv'), index=False)

    # Save a small sample so you can visually verify mapping worked
    sample_cols = [amount_col, 'date', type_col, merchant_col, details_col, 'category_high']
    existing = [c for c in sample_cols if c and c in df.columns]
    df[existing].head(20).to_csv(os.path.join(outdir, 'parsed_sample.csv'), index=False)

    # ---------------- PLOTS ----------------
    plt.rcParams.update({'figure.max_open_warning': 0})

    # Pie - top categories (aggregate 'Other')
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

    # Bar - top merchants
    plt.figure(figsize=(12, 6))
    by_merchant.head(20).plot(kind='bar')
    plt.title('Top merchants (by spending)')
    plt.ylabel('HUF')
    plt.tight_layout()
    plt.savefig(os.path.join(outdir, 'bar_top_merchants.png'))
    plt.close()

    # Line - monthly trend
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

    # Histogram - guard against too many bins
    amt_series = expenses['amount_abs'].dropna()
    if not amt_series.empty:
        unique_vals = amt_series.nunique()
        bins = min(80, unique_vals) if unique_vals > 0 else 10
        bins = max(6, bins)  # ensure at least a few bins
        plt.figure(figsize=(8, 4))
        amt_series.hist(bins=bins)
        plt.title('Amount distribution (expenses)')
        plt.tight_layout()
        plt.savefig(os.path.join(outdir, 'hist_amounts.png'))
        plt.close()

    # Heatmap (weekday vs month) if seaborn available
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

    # --------------- Reporting ---------------
    print("\n=== Summary ===")
    print(f"Total income: {total_income:,.0f} HUF")
    print(f"Total expenses: {total_expenses:,.0f} HUF")
    print(f"Net: {net:,.0f} HUF")
    if savings_rate is not None:
        print(f"Savings rate: {savings_rate*100:.1f}%")

    print("\nTop categories (saved to spending_by_category.csv):")
    print(by_category.head(10).to_string())

    print("\nTop merchants (saved to spending_by_merchant_top500.csv):")
    print(by_merchant.head(10).to_string())

    print("\nRecurring candidates saved to recurring_charges.csv (merchant + approx amount + months_seen + tx_count).")
    print(f"\nSaved outputs and plots to: {outdir}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--file", "-f", required=True, help="Path to transactions CSV")
    p.add_argument("--outdir", "-o", default="analysis_output", help="Output directory")
    p.add_argument("--mapping", "-m", help="Optional mapping JSON (mapping_suggestion.json)")
    args = p.parse_args()
    analyze(args.file, args.outdir, args.mapping)
