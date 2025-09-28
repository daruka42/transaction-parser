#!/usr/bin/env python3
"""
transactions_budget_reco.py

Analyzes transactions, excludes internal transfers, produces monthly category stats and budget recommendations.

Usage:
    python transactions_budget_reco.py --file transactions.csv --mapping inspect_output/mapping_suggestion.json --outdir budget_output

Dependencies:
    pip install pandas matplotlib seaborn
(seaborn optional)
"""

import argparse
import csv
import json
import os
import re

import pandas as pd
import matplotlib.pyplot as plt

try:
    import seaborn as sns
    SEABORN = True
except Exception:
    SEABORN = False


def read_csv_robust(path):
    try:
        return pd.read_csv(path, sep=';', header=None, dtype=str, engine='python')
    except Exception:
        return pd.read_csv(path, sep=';', header=None, dtype=str, engine='python', quoting=csv.QUOTE_NONE)


def colref(x):
    if x is None:
        return None
    if isinstance(x, int):
        return f"col{x}"
    s = str(x).strip()
    if s.isdigit():
        return f"col{int(s)}"
    if re.fullmatch(r'col\d+', s):
        return s
    return s


def parse_dates(series: pd.Series):
    s = series.astype(str).str.strip().replace('', pd.NA)
    formats = ["%Y%m%d", "%Y.%m.%d %H:%M", "%Y.%m.%d", "%d.%m.%Y", "%Y-%m-%d"]
    for fmt in formats:
        parsed = pd.to_datetime(s, format=fmt, errors='coerce')
        if parsed.notna().sum() >= max(1, int(0.2 * len(parsed))):
            return parsed
    return pd.to_datetime(s, errors='coerce', dayfirst=True)


def build_transfer_mask(df, merchant_col, type_col, extra_keywords=None):
    kw = ['NET WEBKÁRTYA', 'NET WEBKARTYA', 'NET WEBKÁRTYA SZÁMLA', 'TRANSFERWISE', 'WISE', 'AZONNALI FIZETÉS BANKON BELÜL', 'BANKON BELÜL', 'ÁTUTALÁS', 'NAPKÖZBENI ÁTUTALÁS']
    if extra_keywords:
        kw = list(set(kw + extra_keywords))
    # check merchant text for any keyword
    def contains_any(text):
        if pd.isna(text):
            return False
        t = str(text).upper()
        return any(k.upper() in t for k in kw)
    mask = df[merchant_col].apply(contains_any)
    # also consider very large single transactions as possible transfers (user can review)
    return mask


def analyze(file_path, mapping_path, outdir, transfer_keywords=None, percentile_for_budget=0.75):
    os.makedirs(outdir, exist_ok=True)
    df = read_csv_robust(file_path)
    df.columns = [f'col{i}' for i in range(df.shape[1])]

    mapping = {}
    if mapping_path:
        with open(mapping_path, 'r', encoding='utf8') as f:
            mapping = json.load(f)

    amount_col = colref(mapping.get('amount')) or 'col2'
    date_col = colref(mapping.get('date')) or 'col4'
    type_col = colref(mapping.get('type')) or 'col1'
    merchant_col = colref(mapping.get('merchant')) or 'col8'
    details_col = colref(mapping.get('details')) or 'col9'
    category_col = colref(mapping.get('category')) or None

    # clean amount
    df[amount_col] = pd.to_numeric(df[amount_col].astype(str).str.replace('"','',regex=False).str.replace(',','',regex=False), errors='coerce')

    # parse date
    df[date_col] = parse_dates(df[date_col])
    df = df.dropna(subset=[amount_col, date_col]).copy()
    df['date'] = df[date_col]
    df['month'] = df['date'].dt.to_period('M')
    df['is_expense'] = df[amount_col].astype(float) < 0
    df['amount_abs'] = df[amount_col].abs()

    # normalize merchant/details
    df['merchant_norm'] = (df[merchant_col].fillna('') + ' ' + df[details_col].fillna('')).astype(str)
    df['merchant_up'] = df['merchant_norm'].str.upper()

    # raw category
    df['raw_category'] = df[category_col].fillna('') if category_col and category_col in df else ''

    # infer category (simple rules; extend if needed)
    def infer_cat(row):
        txt = (str(row['merchant_up']) + ' ' + str(row['raw_category']).upper())
        if any(k in txt for k in ['LIDL', 'TESCO', 'SPAR', 'ALDI', 'PENNY']):
            return 'Groceries'
        if any(k in txt for k in ['TELEKOM', 'DIGI', 'VODAFONE', 'T-MOBILE']):
            return 'Utilities / Telecom'
        if any(k in txt for k in ['MOL', 'SHELL', 'BP', 'TAXI', 'AUTO', 'AUTÓ']):
            return 'Transport / Fuel'
        if any(k in txt for k in ['ALLEGRO', 'TEMU', 'AMAZON', 'PACKETA', 'PUMA', 'ZOOPLUS']):
            return 'Online Shopping'
        if any(k in txt for k in ['CSOMAGDÍJ', 'KÖLTSÉG', 'DÍJ', 'KP.FELVÉT', 'KÁRTYA']):
            return 'Bank Fees'
        if any(k in txt for k in ['LAKÁS', 'JELZÁLOG', 'HITEL', 'RENT', 'CLICK RENT']):
            return 'Housing / Loan'
        if any(k in txt for k in ['NETFLIX', 'SPOTIFY', 'APPLE', 'ELŐFIZETÉS', 'SUBSCRIPTION']):
            return 'Subscriptions'
        if any(k in txt for k in ['ÁRUVISSZAVÉT', 'VISSZATÉRÍTÉ', 'VISSZATÉRÍTÉS']):
            return 'Refund'
        return 'Other'

    df['category_high'] = df.apply(infer_cat, axis=1)

    # mark transfers
    transfer_mask = build_transfer_mask(df, 'merchant_norm', type_col, extra_keywords=transfer_keywords)
    df['is_transfer'] = transfer_mask

    # expenses excluding transfers (these are your real spending)
    expenses = df[(df['is_expense']) & (~df['is_transfer'])].copy()
    transfers = df[df['is_transfer']].copy()
    income = df[~df['is_expense']].copy()

    # totals
    total_income = income['amount_abs'].sum()
    total_expenses_all = df[df['is_expense']]['amount_abs'].sum()
    total_expenses_net = expenses['amount_abs'].sum()  # excluding transfers
    net_all = total_income - total_expenses_all
    net_net = total_income - total_expenses_net
    savings_rate_all = (total_income - total_expenses_all) / total_income if total_income > 0 else None
    savings_rate_net = (total_income - total_expenses_net) / total_income if total_income > 0 else None

    # monthly per-category (exclude transfers)
    monthly = expenses.pivot_table(values='amount_abs', index='month', columns='category_high', aggfunc='sum', fill_value=0).sort_index()
    # monthly totals (exclude transfers)
    monthly_totals = expenses.groupby('month')['amount_abs'].sum().sort_index()

    # monthly statistics per category
    cat_monthly_series = {}
    budgets = {}
    for cat in monthly.columns:
        series = monthly[cat]
        cat_monthly_series[cat] = series
        median = float(series.median())
        perc = float(series.quantile(percentile_for_budget))
        # recommend budget = max(median, 75th percentile) but user may want median for strictness
        budgets[cat] = {
            'median': median,
            f'p{int(percentile_for_budget*100)}': perc,
            'recommended_budget': max(median, perc)  # conservative choice
        }

    # Save outputs
    monthly.to_csv(os.path.join(outdir, 'monthly_by_category_excl_transfers.csv'))
    monthly_totals.to_csv(os.path.join(outdir, 'monthly_totals_excluding_transfers.csv'))
    expenses.to_csv(os.path.join(outdir, 'expenses_excluding_transfers.csv'), index=False)
    transfers.to_csv(os.path.join(outdir, 'transactions_marked_as_transfers.csv'), index=False)

    # Save budgets
    pd.DataFrame.from_dict(budgets, orient='index').to_csv(os.path.join(outdir, 'suggested_budgets_per_category.csv'))

    # plots
    plt.rcParams.update({'figure.max_open_warning': 0})

    # pie of categories (excl transfers)
    by_cat = expenses.groupby('category_high')['amount_abs'].sum().sort_values(ascending=False)
    topN = 8
    top_cats = by_cat.head(topN)
    others = by_cat.sum() - top_cats.sum()
    if others > 0:
        pie_series = top_cats.append(pd.Series({'Other': others}))
    else:
        pie_series = top_cats
    plt.figure(figsize=(8,6))
    pie_series.plot(kind='pie', autopct='%1.1f%%', ylabel='')
    plt.title('Spending by Category (EXCLUDING transfers)')
    plt.tight_layout()
    plt.savefig(os.path.join(outdir, 'pie_excl_transfers.png'))
    plt.close()

    # monthly totals line
    if not monthly_totals.empty:
        plt.figure(figsize=(10,4))
        monthly_totals.plot(marker='o')
        plt.title('Monthly spending (excluding transfers)')
        plt.ylabel('HUF')
        plt.tight_layout()
        plt.savefig(os.path.join(outdir, 'monthly_totals_excl_transfers.png'))
        plt.close()

    # print summary and suggestions
    print('\\n=== SUMMARY (transfers excluded from spending) ===')
    print(f'Total income: {total_income:,.0f} HUF')
    print(f'Total expenses (ALL): {total_expenses_all:,.0f} HUF')
    print(f'Total expenses (EXCL transfers): {total_expenses_net:,.0f} HUF')
    print(f'Net (ALL): {net_all:,.0f} HUF  | Savings rate ALL: { (savings_rate_all*100):.1f}% ' if savings_rate_all is not None else '')
    print(f'Net (EXCL transfers): {net_net:,.0f} HUF  | Savings rate EXCL: { (savings_rate_net*100):.1f}% ' if savings_rate_net is not None else '')

    print('\\nTop categories (EXCLUDING transfers):')
    print(by_cat.head(10).to_string())

    print('\\nTop merchants (EXCLUDING transfers):')
    print(expenses.groupby('merchant_norm')['amount_abs'].sum().sort_values(ascending=False).head(20).to_string())

    # actionable recommendations
    print('\\n=== ACTIONABLE RECOMMENDATIONS ===')
    # 1) Check transfers file
    print(f'1) Review transactions_marked_as_transfers.csv ({len(transfers)} rows). If these are internal transfers, they should remain excluded from \"spending\" totals.')
    # 2) Budget targets per category
    print('2) Suggested budgets per category (recommended_budget column): saved to suggested_budgets_per_category.csv')
    # 3) Quick discretionary cuts
    discretionary = ['Online Shopping', 'Dining / Food', 'Subscriptions', 'Other']
    disc_present = [d for d in discretionary if d in budgets]
    if disc_present:
        joined = ", ".join(disc_present)
        print(f"   If you reduce discretionary categories ({joined}) by 10% you save approx: {total_disc*0.10:,.0f} HUF per month based on current recommended budgets.")
        print(f"   If you reduce them by 20% you save approx: {total_disc*0.20:,.0f} HUF per month.")


    print(f'Outputs saved to: {outdir}')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--file', '-f', required=True)
    parser.add_argument('--mapping', '-m', help='mapping_suggestion.json (optional)')
    parser.add_argument('--outdir', '-o', default='budget_output')
    parser.add_argument('--transfer_keywords', '-t', nargs='*', help='extra merchant keywords to treat as transfers')
    parser.add_argument('--percentile', type=float, default=0.75, help='percentile to use for budget recommendation (0..1)')
    args = parser.parse_args()

    analyze(args.file, args.mapping, args.outdir, transfer_keywords=args.transfer_keywords, percentile_for_budget=args.percentile)
