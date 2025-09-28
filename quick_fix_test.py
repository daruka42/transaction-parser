#!/usr/bin/env python3
"""
Quick test of improved parsing on your CSV
"""

import pandas as pd

def test_improved_parsing():
    # Read your CSV
    df = pd.read_csv('transactions.csv', sep=';', header=None, dtype=str)
    df.columns = [f"col{i}" for i in range(df.shape[1])]
    
    print("🧪 TESTING IMPROVED CATEGORY DETECTION")
    print("=" * 50)
    
    # Based on inspection, we know:
    # col2 = amount, col4 = date, col8 = merchant, col9 = details, col10 = details2
    
    def infer_category_test(row):
        merchant = str(row.get('col8', ''))
        details = str(row.get('col9', ''))
        details2 = str(row.get('col10', ''))
        
        combined = f"{merchant} {details} {details2}".upper()
        
        if any(k in combined for k in ['TEMU']):
            return 'Online Shopping (TEMU)'
        elif any(k in combined for k in ['ALLEGRO']):
            return 'Online Shopping (Allegro)'
        elif any(k in combined for k in ['GOOGLE', 'YOUTUBE']):
            return 'Subscriptions (Google)'
        elif any(k in combined for k in ['WISE', 'TRANSFERWISE']):
            return 'Financial Services'
        elif any(k in combined for k in ['BOLT']):
            return 'Transport (Bolt)'
        elif any(k in combined for k in ['WOLT']):
            return 'Food Delivery (Wolt)'
        elif any(k in combined for k in ['MOL']):
            return 'Fuel (MOL)'
        elif any(k in combined for k in ['TELEKOM']):
            return 'Telecom'
        elif any(k in combined for k in ['UDEMY']):
            return 'Education'
        else:
            return 'Other'
    
    # Apply improved categorization
    df['improved_category'] = df.apply(infer_category_test, axis=1)
    
    # Show results
    category_counts = df['improved_category'].value_counts()
    print("📊 IMPROVED CATEGORY BREAKDOWN:")
    for category, count in category_counts.items():
        print(f"   {category}: {count} transactions")
    
    # Show specific examples
    print(f"\n🛒 ONLINE SHOPPING EXAMPLES:")
    online_shopping = df[df['improved_category'].str.contains('Online Shopping')]
    for idx, row in online_shopping.head(5).iterrows():
        print(f"   {row['col8']} | {row['col9']} | Amount: {row['col2']}")
    
    print(f"\n🚗 TRANSPORT EXAMPLES:")
    transport = df[df['improved_category'].str.contains('Transport|Fuel')]
    for idx, row in transport.head(5).iterrows():
        print(f"   {row['col8']} | {row['col9']} | Amount: {row['col2']}")
    
    return df

if __name__ == "__main__":
    test_improved_parsing()