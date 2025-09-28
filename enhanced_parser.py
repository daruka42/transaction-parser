#!/usr/bin/env python3
"""
Enhanced CSV parser with better column detection and validation - UPDATED
"""

import pandas as pd
import numpy as np
import re
from typing import Dict, List, Tuple, Optional

def smart_column_detection(df: pd.DataFrame) -> Dict[str, Optional[str]]:
    """Use multiple heuristics to detect columns more accurately - IMPROVED VERSION"""
    
    results = {}
    
    # Amount column detection (looking for negative values, reasonable ranges)
    amount_col = None
    best_amount_score = 0
    for col in df.columns:
        score = 0
        series = df[col].astype(str).str.strip()
        
        # Check for numeric patterns (with possible negative signs, commas, quotes)
        clean_series = series.str.replace('"', '').str.replace(',', '').str.replace(' ', '')
        numeric_pattern = clean_series.str.match(r'^-?\d+\.?\d*$', na=False)
        score += numeric_pattern.mean() * 100
        
        # Check for reasonable amount ranges (not account numbers or dates)
        try:
            numeric_vals = pd.to_numeric(clean_series, errors='coerce')
            if not numeric_vals.isna().all():
                # Reasonable transaction amounts (not account numbers)
                reasonable_range = (numeric_vals.abs() > 0) & (numeric_vals.abs() < 10000000)
                score += reasonable_range.mean() * 50
                
                # Has both positive and negative values (typical for transactions)
                has_both_signs = (numeric_vals > 0).any() and (numeric_vals < 0).any()
                if has_both_signs:
                    score += 30
        except:
            pass
            
        if score > best_amount_score:
            best_amount_score = score
            amount_col = col
    
    results['amount'] = amount_col
    
    # Date column detection (looking for YYYYMMDD pattern)
    date_col = None
    best_date_score = 0
    for col in df.columns:
        score = 0
        series = df[col].astype(str).str.strip()
        
        # Check for YYYYMMDD pattern (8 digits)
        yyyymmdd_pattern = series.str.match(r'^\d{8}$', na=False)
        if yyyymmdd_pattern.mean() > 0.8:
            score += 100
        
        # Try parsing as dates
        try:
            parsed_dates = pd.to_datetime(series, format='%Y%m%d', errors='coerce')
            valid_date_ratio = parsed_dates.notna().mean()
            score += valid_date_ratio * 80
        except:
            pass
        
        if score > best_date_score:
            best_date_score = score
            date_col = col
    
    results['date'] = date_col
    
    # Merchant/Description column detection - IMPROVED TO USE MULTIPLE COLUMNS
    merchant_cols = []
    for col in df.columns:
        if col == amount_col or col == date_col:
            continue
            
        score = 0
        series = df[col].astype(str).str.strip()
        
        # Check for text variety (not codes or IDs)
        avg_length = series.str.len().mean()
        if avg_length > 5:
            score += 30
        
        # Check for uniqueness (merchants should be somewhat varied)
        uniqueness = series.nunique() / len(series) if len(series) > 0 else 0
        if 0.1 < uniqueness < 0.9:  # Not too unique (not IDs) but not too repetitive
            score += 40
        
        # Check for merchant-like patterns - EXPANDED LIST
        merchant_indicators = [
            'LIDL', 'TESCO', 'SPAR', 'ALDI', 'PENNY', 'CBA',
            'MOL', 'SHELL', 'BP', 'OMV',
            'TELEKOM', 'VODAFONE', 'DIGI', 'T-MOBILE',
            'TEMU', 'AMAZON', 'ALLEGRO', 'EBAY', 'ALIEXPRESS',
            'GOOGLE', 'APPLE', 'MICROSOFT', 'NETFLIX', 'SPOTIFY',
            'WISE', 'TRANSFERWISE', 'REVOLUT', 'PAYPAL',
            'BOLT', 'UBER', 'WOLT', 'FOODPANDA',
            'BANK', 'CARD', 'TRANSFER', 'ATM', 'KFT', 'BT', 'ZRT'
        ]
        has_merchant_words = series.str.upper().str.contains('|'.join(merchant_indicators), na=False).mean()
        score += has_merchant_words * 60
        
        if score > 50:  # Threshold for merchant columns
            merchant_cols.append((col, score))
    
    # Sort by score and take the best ones
    merchant_cols.sort(key=lambda x: x[1], reverse=True)
    
    # Primary merchant column
    results['merchant'] = merchant_cols[0][0] if merchant_cols else None
    
    # Secondary merchant/details columns
    results['details'] = merchant_cols[1][0] if len(merchant_cols) > 1 else None
    results['details2'] = merchant_cols[2][0] if len(merchant_cols) > 2 else None
    
    # Type column detection (usually short codes like 'T', 'J')
    type_col = None
    best_type_score = 0
    for col in df.columns:
        if col in [amount_col, date_col] + [mc[0] for mc in merchant_cols]:
            continue
            
        score = 0
        series = df[col].astype(str).str.strip()
        
        # Check for short codes
        avg_length = series.str.len().mean()
        if 1 <= avg_length <= 3:
            score += 50
        
        # Check for limited unique values (types should be categorical)
        unique_count = series.nunique()
        if 2 <= unique_count <= 10:
            score += 40
        
        if score > best_type_score:
            best_type_score = score
            type_col = col
    
    results['type'] = type_col
    
    # Category column (usually has category-like words)
    category_col = None
    best_category_score = 0
    for col in df.columns:
        if col in [amount_col, date_col, type_col] + [mc[0] for mc in merchant_cols]:
            continue
            
        score = 0
        series = df[col].astype(str).str.strip()
        
        # Check for category-like words - HUNGARIAN BANK CATEGORIES
        category_indicators = [
            'VÁSÁRLÁS', 'ÁTUTALÁS', 'KÖLTSÉG', 'CSOMAGDÍJ', 'FELVÉT',
            'PAYMENT', 'PURCHASE', 'TRANSFER', 'FEE', 'WITHDRAWAL',
            'IDŐSZAKOS', 'HAVI', 'ESETI', 'AZONNALI', 'KÉSZPÉNZ'
        ]
        has_category_words = series.str.upper().str.contains('|'.join(category_indicators), na=False).mean()
        score += has_category_words * 80
        
        # Moderate uniqueness (categories repeat but aren't too few)
        unique_count = series.nunique()
        if 3 <= unique_count <= 20:
            score += 30
        
        if score > best_category_score:
            best_category_score = score
            category_col = col
    
    results['category'] = category_col
    
    return results

def enhanced_csv_reader(file_path: str) -> Tuple[pd.DataFrame, Dict[str, Optional[str]], Dict[str, float]]:
    """Read CSV and return DataFrame with detected column mapping and confidence scores"""
    
    # Try different separators and encodings
    separators = [';', ',', '\t']
    encodings = ['utf-8', 'latin-1', 'cp1252']
    
    df = None
    for sep in separators:
        for encoding in encodings:
            try:
                df = pd.read_csv(file_path, sep=sep, header=None, dtype=str, 
                               encoding=encoding, engine='python')
                if df.shape[1] > 5:  # Reasonable number of columns
                    break
            except:
                continue
        if df is not None and df.shape[1] > 5:
            break
    
    if df is None:
        raise ValueError("Could not read CSV file with any common format")
    
    # Assign generic column names
    df.columns = [f"col{i}" for i in range(df.shape[1])]
    
    # Detect columns
    mapping = smart_column_detection(df)
    
    # Validate detection
    scores = validate_detection(df, mapping)
    
    return df, mapping, scores

def validate_detection(df: pd.DataFrame, mapping: Dict[str, Optional[str]]) -> Dict[str, float]:
    """Validate the quality of column detection"""
    scores = {}
    
    if mapping['amount']:
        try:
            clean_amounts = df[mapping['amount']].astype(str).str.replace('"', '').str.replace(',', '')
            numeric_amounts = pd.to_numeric(clean_amounts, errors='coerce')
            scores['amount'] = numeric_amounts.notna().mean()
        except:
            scores['amount'] = 0.0
    else:
        scores['amount'] = 0.0
    
    if mapping['date']:
        try:
            parsed_dates = pd.to_datetime(df[mapping['date']], format='%Y%m%d', errors='coerce')
            scores['date'] = parsed_dates.notna().mean()
        except:
            scores['date'] = 0.0
    else:
        scores['date'] = 0.0
    
    return scores