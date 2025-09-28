#!/usr/bin/env python3
"""
Simple runner script for the transaction analyzer
"""

import os
import sys
from main_analyzer import analyze_transactions

def main():
    # Configuration
    csv_file = "transactions.csv"  # Your CSV file
    output_dir = "dashboard_output"
    mapping_file = "inspect_output/mapping_suggestion.json"  # Optional
    
    print("🚀 Starting comprehensive transaction analysis...")
    print(f"📁 Input file: {csv_file}")
    print(f"📁 Output directory: {output_dir}")
    
    # Check if files exist
    if not os.path.exists(csv_file):
        print(f"❌ Error: {csv_file} not found!")
        print("Please make sure your transactions.csv file is in the current directory.")
        return
    
    # Run the analysis
    try:
        result = analyze_transactions(
            file_path=csv_file,
            outdir=output_dir,
            mapping_file=mapping_file if os.path.exists(mapping_file) else None
        )
        
        if result:
            print("\n" + "="*60)
            print("🎉 ANALYSIS COMPLETE!")
            print("="*60)
            print(f"📊 Dashboard: {result['dashboard_file']}")
            print(f"💰 Money leaks found: {len(result['money_leaks'])}")
            print(f"💡 Recommendations: {sum(len(recs) for recs in result['recommendations'].values())}")
            print(f"💸 Potential savings: {sum(leak.potential_savings for leak in result['money_leaks']):,.0f} HUF/year")
            print("\n🌐 Open the HTML dashboard in your browser to explore your financial insights!")
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()