#!/usr/bin/env python3
"""
Main transaction analyzer that ties everything together
"""

import argparse
import os
import json
import pandas as pd
import numpy as np
from datetime import datetime
import sys

# Import our modules
from enhanced_parser import enhanced_csv_reader, smart_column_detection
from money_leak_detector import detect_money_leaks
from recommendations import generate_recommendations, calculate_potential_savings, prioritize_recommendations
from html_dashboard_generator import generate_html_dashboard

def convert_to_json_serializable(obj):
    """Convert numpy/pandas types to JSON serializable types"""
    if isinstance(obj, (np.integer, np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.floating, np.float64, np.float32)):
        return float(obj)
    elif isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, pd.Series):
        return obj.to_dict()
    elif isinstance(obj, pd.DataFrame):
        return obj.to_dict('records')
    elif isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    elif isinstance(obj, pd.Period):
        return str(obj)
    elif isinstance(obj, (pd.Timedelta, np.timedelta64)):
        return str(obj)
    elif isinstance(obj, dict):
        return {key: convert_to_json_serializable(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [convert_to_json_serializable(item) for item in obj]
    elif hasattr(obj, 'item'):  # numpy scalars
        return obj.item()
    elif hasattr(obj, 'isoformat'):  # datetime objects
        return obj.isoformat()
    else:
        return obj

def infer_category_improved(merchant_text: str, details_text: str, details2_text: str, category_text: str) -> str:
    """
    Improved category inference using multiple text sources
    Based on the actual data we found in your CSV
    """
    
    # Combine all text sources
    combined_text = ' '.join([
        str(merchant_text or ''),
        str(details_text or ''),
        str(details2_text or ''),
        str(category_text or '')
    ]).upper()
    
    # GROCERIES & FOOD
    if any(keyword in combined_text for keyword in [
        'LIDL', 'TESCO', 'SPAR', 'ALDI', 'PENNY', 'CBA', 'ROSSMANN',
        'COOP', 'INTERSPAR', 'REAL', 'AUCHAN', 'METRO'
    ]):
        return 'Groceries'
    
    # ONLINE SHOPPING - Based on what we found in your data!
    if any(keyword in combined_text for keyword in [
        'TEMU', 'AMAZON', 'ALLEGRO', 'EBAY', 'ALIEXPRESS', 'WISH',
        'EMAG', 'EXTREME DIGITAL', 'ALZA', 'PCGARAGE'
    ]):
        return 'Online Shopping'
    
    # TRANSPORT & FUEL
    if any(keyword in combined_text for keyword in [
        'MOL', 'SHELL', 'BP', 'OMV', 'LUKOIL', 'AGIP',
        'BOLT', 'UBER', 'TAXI', 'BKK', 'MÁV', 'VOLÁN'
    ]):
        return 'Transport / Fuel'
    
    # FOOD DELIVERY & RESTAURANTS
    if any(keyword in combined_text for keyword in [
        'WOLT', 'FOODPANDA', 'NETPINCÉR', 'PIZZA', 'MCDONALD',
        'KFC', 'BURGER', 'ÉTTEREM', 'RESTAURANT', 'SAMURAI'
    ]):
        return 'Dining / Food Delivery'
    
    # UTILITIES & TELECOM
    if any(keyword in combined_text for keyword in [
        'TELEKOM', 'VODAFONE', 'DIGI', 'T-MOBILE', 'TELENOR',
        'EON', 'ELMŰ', 'FŐGÁZ', 'FŐVÁROSI VÍZMŰVEK'
    ]):
        return 'Utilities / Telecom'
    
    # SUBSCRIPTIONS & DIGITAL SERVICES
    if any(keyword in combined_text for keyword in [
        'NETFLIX', 'SPOTIFY', 'APPLE', 'GOOGLE', 'MICROSOFT',
        'YOUTUBE', 'AMAZON PRIME', 'HBO', 'DISNEY'
    ]):
        return 'Subscriptions'
    
    # FINANCIAL SERVICES & TRANSFERS
    if any(keyword in combined_text for keyword in [
        'WISE', 'TRANSFERWISE', 'REVOLUT', 'PAYPAL', 'BARION',
        'ÁTUTALÁS', 'TRANSFER', 'AZONNALI FIZETÉS'
    ]):
        return 'Financial Services / Transfers'
    
    # BANK FEES & CHARGES
    if any(keyword in combined_text for keyword in [
        'KÖLTSÉG', 'CSOMAGDÍJ', 'DÍJ', 'FEE', 'CHARGE',
        'FELVÉT', 'ATM', 'KÉSZPÉNZ', 'HAVI CSOMAGDÍJ'
    ]):
        return 'Bank Fees'
    
    # LOANS & CREDIT
    if any(keyword in combined_text for keyword in [
        'KÖLCSÖN', 'HITEL', 'TÖRLESZTÉS', 'LOAN', 'CREDIT',
        'BABAVÁRÓ', 'SZEMÉLYI KÖLCSÖN'
    ]):
        return 'Loans / Credit'
    
    # EDUCATION & COURSES
    if any(keyword in combined_text for keyword in [
        'UDEMY', 'COURSERA', 'UNIVERSITY', 'SCHOOL', 'COURSE',
        'OKTATÁS', 'TANFOLYAM'
    ]):
        return 'Education'
    
    # HEALTH & PHARMACY
    if any(keyword in combined_text for keyword in [
        'GYÓGYSZERTÁR', 'PHARMACY', 'TESCO GYÓGYSZERTÁR',
        'ROSSMANN', 'DM', 'EGÉSZSÉG'
    ]):
        return 'Health / Pharmacy'
    
    # ENTERTAINMENT & LEISURE
    if any(keyword in combined_text for keyword in [
        'CINEMA', 'MOZI', 'THEATER', 'SZÍNHÁZ', 'KONCERT',
        'SPORT', 'FITNESS', 'GYM'
    ]):
        return 'Entertainment'
    
    # Check Hungarian bank category codes
    if any(keyword in combined_text for keyword in [
        'VÁSÁRLÁS KÁRTYÁVAL'
    ]):
        return 'Card Purchase'
    
    if any(keyword in combined_text for keyword in [
        'IDŐSZAKOS KÖLTSÉGEK'
    ]):
        return 'Periodic Costs'
    
    # DEFAULT
    return 'Other'

def analyze_transactions(file_path: str, outdir: str = "dashboard_output", mapping_file: str = None):
    """Main analysis function that orchestrates everything"""
    
    print("🚀 Starting comprehensive transaction analysis...")
    
    # Create output directory
    os.makedirs(outdir, exist_ok=True)
    
    # Step 1: Enhanced CSV reading and column detection
    print("📊 Reading and parsing CSV file...")
    try:
        df, detected_mapping, confidence_scores = enhanced_csv_reader(file_path)
        print(f"✅ Successfully read {len(df)} transactions with {df.shape[1]} columns")
        print(f"📋 Column detection confidence: {confidence_scores}")
        print(f"🔍 Detected mapping: {detected_mapping}")
    except Exception as e:
        print(f"❌ Error reading CSV: {e}")
        return None
    
    # Override with manual mapping if provided
    if mapping_file and os.path.exists(mapping_file):
        print(f"📝 Loading manual column mapping from {mapping_file}")
        try:
            with open(mapping_file, 'r', encoding='utf-8') as f:
                manual_mapping = json.load(f)
            
            # Convert manual mapping to column names
            for key, value in manual_mapping.items():
                if isinstance(value, int):
                    detected_mapping[key] = f"col{value}"
                elif isinstance(value, str) and value.isdigit():
                    detected_mapping[key] = f"col{int(value)}"
                else:
                    detected_mapping[key] = value
        except Exception as e:
            print(f"⚠️ Warning: Could not load mapping file: {e}")
    
    # Step 2: Data preprocessing
    print("🔧 Preprocessing transaction data...")
    
    amount_col = detected_mapping.get('amount') or 'col2'
    date_col = detected_mapping.get('date') or 'col4'
    merchant_col = detected_mapping.get('merchant') or 'col8'
    details_col = detected_mapping.get('details') or 'col9'
    details2_col = detected_mapping.get('details2') or 'col10'
    category_col = detected_mapping.get('category') or 'col12'
    
    print(f"📋 Using columns:")
    print(f"   Amount: {amount_col}")
    print(f"   Date: {date_col}")
    print(f"   Merchant: {merchant_col}")
    print(f"   Details: {details_col}")
    print(f"   Details2: {details2_col}")
    print(f"   Category: {category_col}")
    
    # Clean and convert amount column
    df[amount_col] = pd.to_numeric(
        df[amount_col].astype(str).str.replace('"', '').str.replace(',', '').str.replace(' ', ''),
        errors='coerce'
    )
    
    # Parse dates
    df[date_col] = pd.to_datetime(df[date_col], format='%Y%m%d', errors='coerce')
    if df[date_col].isna().all():
        df[date_col] = pd.to_datetime(df[date_col], errors='coerce')
    
    # Remove rows with invalid data
    initial_count = len(df)
    df = df.dropna(subset=[amount_col, date_col]).copy()
    final_count = len(df)
    print(f"📉 Removed {initial_count - final_count} rows with invalid data")
    
    # Add derived columns
    df['is_expense'] = df[amount_col] < 0
    df['amount_abs'] = df[amount_col].abs()
    df['date'] = df[date_col]
    df['month'] = df['date'].dt.to_period('M')
    df['weekday'] = df['date'].dt.day_name()
    df['hour'] = df['date'].dt.hour
    
    # IMPROVED: Normalize merchant/details text using multiple columns
    merchant_texts = []
    
    # Primary merchant column
    if merchant_col and merchant_col in df.columns:
        merchant_texts.append(df[merchant_col].fillna('').astype(str))
    
    # Secondary details columns
    if details_col and details_col in df.columns:
        merchant_texts.append(df[details_col].fillna('').astype(str))
    
    if details2_col and details2_col in df.columns:
        merchant_texts.append(df[details2_col].fillna('').astype(str))
    
    # Combine all merchant text sources
    if merchant_texts:
        df['merchant_norm'] = pd.concat(merchant_texts, axis=1).apply(
            lambda row: ' '.join(row.astype(str)), axis=1
        ).str.strip().str.upper()
    else:
        df['merchant_norm'] = ''
    
    # IMPROVED: Category inference using improved function with multiple columns
    df['category_high'] = df.apply(lambda row: infer_category_improved(
        row.get(merchant_col, '') if merchant_col in df.columns else '',
        row.get(details_col, '') if details_col in df.columns else '',
        row.get(details2_col, '') if details2_col in df.columns else '',
        row.get(category_col, '') if category_col in df.columns else ''
    ), axis=1)
    
    # Show category breakdown
    print(f"📊 Category breakdown:")
    category_counts = df['category_high'].value_counts()
    for category, count in category_counts.head(10).items():
        print(f"   {category}: {count} transactions")
    
    # Separate expenses and income
    expenses = df[df['is_expense']].copy()
    income = df[~df['is_expense']].copy()
    
    print(f"💰 Found {len(income)} income transactions and {len(expenses)} expense transactions")
    
    # Step 3: Basic analysis
    print("📈 Performing spending analysis...")
    
    total_income = income['amount_abs'].sum()
    total_expenses = expenses['amount_abs'].sum()
    net = total_income - total_expenses
    savings_rate = (net / total_income) if total_income > 0 else None
    
    # Aggregations
    by_category = expenses.groupby('category_high')['amount_abs'].sum().sort_values(ascending=False)
    by_merchant = expenses.groupby('merchant_norm')['amount_abs'].sum().sort_values(ascending=False)
    by_month = expenses.groupby('month')['amount_abs'].sum().sort_index()
    
    # Recurring detection
    recurring = expenses.groupby(['merchant_norm', expenses['amount_abs'].round(-2)]).agg(
        months_seen=('month', lambda x: x.nunique()),
        tx_count=('amount_abs', 'size'),
        total=('amount_abs', 'sum')
    ).reset_index()
    recurring = recurring[(recurring['months_seen'] >= 3) & (recurring['tx_count'] >= 3)].sort_values('total', ascending=False)
    
    # Date range
    date_range_days = (df['date'].max() - df['date'].min()).days
    date_range_str = f"{df['date'].min().strftime('%Y-%m-%d')} to {df['date'].max().strftime('%Y-%m-%d')}"
    
    # Compile analysis data
    analysis_data = {
        'total_income': total_income,
        'total_expenses': total_expenses,
        'net': net,
        'savings_rate': savings_rate,
        'by_category': by_category,
        'by_merchant': by_merchant,
        'by_month': by_month,
        'recurring': recurring,
        'expenses': expenses,
        'income': income,
        'date_range': date_range_str,
        'date_range_days': date_range_days
    }
    
    print(f"💡 Analysis summary:")
    print(f"   💰 Total income: {total_income:,.0f} HUF")
    print(f"   💸 Total expenses: {total_expenses:,.0f} HUF")
    print(f"   📊 Savings rate: {savings_rate*100:.1f}%" if savings_rate else "   📊 Savings rate: N/A")
    print(f"   📅 Date range: {date_range_str}")
    
    # Step 4: Money leak detection
    print("🔍 Detecting money leaks...")
    
    money_leaks = detect_money_leaks(df, amount_col, date_col, merchant_col, details_col)
    
    total_leak_savings = sum(leak.potential_savings for leak in money_leaks)
    print(f"🚨 Found {len(money_leaks)} money leaks with potential savings of {total_leak_savings:,.0f} HUF/year")
    
    # Step 5: Generate recommendations
    print("💡 Generating personalized recommendations...")
    
    recommendations = generate_recommendations(df, money_leaks, analysis_data)
    recommendations = prioritize_recommendations(recommendations, max_per_category=5)
    
    total_rec_savings = calculate_potential_savings(recommendations)
    print(f"📋 Generated recommendations with potential savings:")
    for timeframe, savings in total_rec_savings.items():
        count = len(recommendations[timeframe])
        print(f"   {timeframe}: {count} recommendations, {savings:,.0f} HUF potential savings")
    
    # Step 6: Generate HTML dashboard
    print("🎨 Generating interactive HTML dashboard...")
    
    dashboard_file = generate_html_dashboard(
        df, analysis_data, money_leaks, recommendations, outdir, detected_mapping
    )
    
    # Step 7: Save additional outputs
    print("💾 Saving additional analysis files...")
    
    # Save CSV summaries
    by_category.to_csv(os.path.join(outdir, 'spending_by_category.csv'))
    by_merchant.head(100).to_csv(os.path.join(outdir, 'top_merchants.csv'))
    by_month.to_csv(os.path.join(outdir, 'monthly_spending.csv'))
    recurring.to_csv(os.path.join(outdir, 'recurring_charges.csv'), index=False)
    
    # Save money leaks as JSON (with proper serialization)
    leaks_data = []
    for leak in money_leaks:
        leaks_data.append({
            'type': leak.leak_type,
            'description': leak.description,
            'amount': float(leak.amount),
            'frequency': leak.frequency,
            'potential_savings': float(leak.potential_savings),
            'difficulty': leak.difficulty,
            'action_items': leak.action_items,
            'evidence': convert_to_json_serializable(leak.evidence)
        })
    
    with open(os.path.join(outdir, 'money_leaks.json'), 'w', encoding='utf-8') as f:
        json.dump(leaks_data, f, indent=2, ensure_ascii=False)
    
    # Save recommendations as JSON (with proper serialization)
    recs_data = {}
    for timeframe, recs in recommendations.items():
        recs_data[timeframe] = []
        for rec in recs:
            recs_data[timeframe].append({
                'category': rec.category,
                'title': rec.title,
                'description': rec.description,
                'potential_savings': float(rec.potential_savings),
                'difficulty': rec.difficulty,
                'timeframe': rec.timeframe,
                'action_steps': rec.action_steps,
                'priority': int(rec.priority)
            })
    
    with open(os.path.join(outdir, 'recommendations.json'), 'w', encoding='utf-8') as f:
        json.dump(recs_data, f, indent=2, ensure_ascii=False)
    
    # Save analysis summary (with proper serialization)
    summary = {
        'analysis_date': datetime.now().isoformat(),
        'file_analyzed': file_path,
        'total_transactions': int(len(df)),
        'date_range': date_range_str,
        'total_income': float(total_income),
        'total_expenses': float(total_expenses),
        'net_amount': float(net),
        'savings_rate': float(savings_rate) if savings_rate else None,
        'money_leaks_found': int(len(money_leaks)),
        'total_potential_leak_savings': float(total_leak_savings),
        'recommendations_generated': int(sum(len(recs) for recs in recommendations.values())),
        'column_mapping_used': convert_to_json_serializable(detected_mapping),
        'confidence_scores': convert_to_json_serializable(confidence_scores)
    }
    
    with open(os.path.join(outdir, 'analysis_summary.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    print(f"\n✅ Analysis complete! Results saved to: {outdir}")
    print(f"🌐 Open the dashboard: {dashboard_file}")
    print(f"📊 Key findings:")
    print(f"   • {len(money_leaks)} money leaks detected")
    print(f"   • {total_leak_savings:,.0f} HUF potential annual savings")
    print(f"   • {sum(len(recs) for recs in recommendations.values())} actionable recommendations")
    print(f"   • Top spending category: {by_category.index[0] if not by_category.empty else 'N/A'}")
    
    return {
        'dashboard_file': dashboard_file,
        'analysis_data': analysis_data,
        'money_leaks': money_leaks,
        'recommendations': recommendations,
        'summary': summary
    }

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Comprehensive transaction analysis with money leak detection')
    parser.add_argument('--file', '-f', required=True, help='Path to transactions CSV file')
    parser.add_argument('--outdir', '-o', default='dashboard_output', help='Output directory for results')
    parser.add_argument('--mapping', '-m', help='Optional JSON file with column mapping')
    
    args = parser.parse_args()
    
    if not os.path.exists(args.file):
        print(f"❌ Error: File {args.file} not found")
        sys.exit(1)
    
    try:
        result = analyze_transactions(args.file, args.outdir, args.mapping)
        if result:
            print(f"\n🎉 Success! Open {result['dashboard_file']} in your browser to view the dashboard.")
    except Exception as e:
        print(f"❌ Error during analysis: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)