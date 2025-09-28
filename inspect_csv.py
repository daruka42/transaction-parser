#!/usr/bin/env python3
"""
CSV Inspector - Let's see what's really in your transactions.csv
"""

import pandas as pd
import csv

def inspect_csv(file_path="transactions.csv"):
    print("🔍 INSPECTING YOUR CSV FILE")
    print("=" * 50)
    
    # Try reading with different separators
    separators = [';', ',', '\t', '|']
    
    for sep in separators:
        try:
            print(f"\n📊 Trying separator: '{sep}'")
            df = pd.read_csv(file_path, sep=sep, header=None, dtype=str, nrows=10)
            print(f"   Columns found: {df.shape[1]}")
            print(f"   Sample rows: {df.shape[0]}")
            
            if df.shape[1] > 5:  # Reasonable number of columns
                print(f"✅ This looks good! Using separator: '{sep}'")
                
                # Read full file
                df_full = pd.read_csv(file_path, sep=sep, header=None, dtype=str)
                print(f"\n📈 FULL FILE STATS:")
                print(f"   Total rows: {len(df_full)}")
                print(f"   Total columns: {df_full.shape[1]}")
                
                # Show column samples
                print(f"\n📋 COLUMN SAMPLES (first 5 rows):")
                df_full.columns = [f"col{i}" for i in range(df_full.shape[1])]
                
                for i, col in enumerate(df_full.columns):
                    sample_values = df_full[col].head(5).tolist()
                    print(f"   {col}: {sample_values}")
                
                # Look for merchant-like columns
                print(f"\n🏪 LOOKING FOR MERCHANT/DESCRIPTION COLUMNS:")
                for i, col in enumerate(df_full.columns):
                    sample_text = ' '.join(df_full[col].fillna('').astype(str).head(10).tolist()).upper()
                    
                    # Check for online shops
                    online_shops = ['TEMU', 'AMAZON', 'ALLEGRO', 'EBAY', 'ALIEXPRESS']
                    found_shops = [shop for shop in online_shops if shop in sample_text]
                    
                    if found_shops:
                        print(f"   🛒 {col} contains online shops: {found_shops}")
                    
                    # Check for other merchants
                    merchants = ['LIDL', 'TESCO', 'SPAR', 'MOL', 'SHELL', 'TELEKOM']
                    found_merchants = [merchant for merchant in merchants if merchant in sample_text]
                    
                    if found_merchants:
                        print(f"   🏪 {col} contains merchants: {found_merchants}")
                
                # Show some actual merchant data
                print(f"\n🔍 DETAILED MERCHANT ANALYSIS:")
                for i, col in enumerate(df_full.columns):
                    if i >= 6:  # Focus on likely merchant columns (col6+)
                        unique_values = df_full[col].dropna().unique()[:10]
                        if len(unique_values) > 0:
                            print(f"\n   {col} sample values:")
                            for val in unique_values:
                                if len(str(val)) > 3:  # Skip short codes
                                    print(f"     - {val}")
                
                return df_full, sep
                
        except Exception as e:
            print(f"   ❌ Failed with separator '{sep}': {e}")
    
    print("\n❌ Could not parse CSV with any common separator")
    return None, None

def find_online_shops(df, separator):
    """Look specifically for online shopping patterns"""
    print(f"\n🛒 HUNTING FOR ONLINE SHOPS...")
    print("=" * 40)
    
    online_keywords = [
        'TEMU', 'AMAZON', 'ALLEGRO', 'EBAY', 'ALIEXPRESS', 'WISH',
        'BOOKING', 'AIRBNB', 'UBER', 'BOLT', 'WOLT', 'FOODPANDA',
        'NETFLIX', 'SPOTIFY', 'APPLE', 'GOOGLE', 'MICROSOFT',
        'PAYPAL', 'REVOLUT', 'WISE', 'TRANSFERWISE'
    ]
    
    found_shops = {}
    
    for col in df.columns:
        col_text = ' '.join(df[col].fillna('').astype(str).tolist()).upper()
        
        for keyword in online_keywords:
            if keyword in col_text:
                if col not in found_shops:
                    found_shops[col] = []
                found_shops[col].append(keyword)
                
                # Show actual transactions
                matching_rows = df[df[col].str.upper().str.contains(keyword, na=False)]
                if len(matching_rows) > 0:
                    print(f"\n🎯 Found {keyword} in {col}:")
                    for idx, row in matching_rows.head(3).iterrows():
                        print(f"     Row {idx}: {row[col]}")
    
    if found_shops:
        print(f"\n✅ ONLINE SHOPS FOUND IN THESE COLUMNS:")
        for col, shops in found_shops.items():
            print(f"   {col}: {shops}")
    else:
        print(f"\n❌ No obvious online shops found. Let's check all text columns...")
        
        # Show all text-heavy columns
        for col in df.columns:
            avg_length = df[col].astype(str).str.len().mean()
            if avg_length > 10:  # Likely description columns
                print(f"\n📝 {col} (avg length: {avg_length:.1f}):")
                sample_values = df[col].dropna().head(10).tolist()
                for val in sample_values:
                    print(f"     {val}")

if __name__ == "__main__":
    df, separator = inspect_csv()
    
    if df is not None:
        find_online_shops(df, separator)
        
        print(f"\n💡 RECOMMENDATIONS:")
        print(f"   1. Use separator: '{separator}'")
        print(f"   2. Check columns with merchant data for better parsing")
        print(f"   3. Update category detection keywords")
        print(f"   4. Consider multiple columns for merchant detection")