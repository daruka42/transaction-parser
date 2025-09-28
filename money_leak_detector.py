#!/usr/bin/env python3
"""
Advanced money leak detection algorithms
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Any
import re

class MoneyLeak:
    def __init__(self, leak_type: str, description: str, amount: float, 
                 frequency: str, potential_savings: float, difficulty: str, 
                 action_items: List[str], evidence: Dict[str, Any]):
        self.leak_type = leak_type
        self.description = description
        self.amount = amount
        self.frequency = frequency
        self.potential_savings = potential_savings
        self.difficulty = difficulty
        self.action_items = action_items
        self.evidence = evidence

def detect_money_leaks(df: pd.DataFrame, amount_col: str, date_col: str, 
                      merchant_col: str, details_col: str = None) -> List[MoneyLeak]:
    """Detect various types of money leaks"""
    
    # Prepare data
    expenses = df[df[amount_col] < 0].copy()
    expenses['amount_abs'] = expenses[amount_col].abs()
    expenses['date'] = pd.to_datetime(expenses[date_col])
    expenses['month'] = expenses['date'].dt.to_period('M')
    expenses['weekday'] = expenses['date'].dt.day_name()
    expenses['hour'] = expenses['date'].dt.hour
    
    leaks = []
    
    # 1. Subscription creep detection
    subscription_leaks = detect_subscription_growth(expenses, merchant_col, 'amount_abs', 'date')
    leaks.extend(subscription_leaks)
    
    # 2. Impulse spending patterns
    impulse_leaks = detect_impulse_spending(expenses, 'amount_abs', 'date', 'hour', 'weekday')
    leaks.extend(impulse_leaks)
    
    # 3. Fee accumulation
    fee_leaks = detect_fee_accumulation(expenses, merchant_col, details_col, 'amount_abs')
    leaks.extend(fee_leaks)
    
    # 4. Duplicate charges
    duplicate_leaks = detect_duplicate_charges(expenses, merchant_col, 'amount_abs', 'date')
    leaks.extend(duplicate_leaks)
    
    # 5. Weekend spending spikes
    weekend_leaks = detect_weekend_spending(expenses, 'weekday', 'amount_abs')
    leaks.extend(weekend_leaks)
    
    # 6. Small frequent purchases
    small_purchase_leaks = detect_small_frequent_purchases(expenses, merchant_col, 'amount_abs', 'date')
    leaks.extend(small_purchase_leaks)
    
    # 7. Forgotten subscriptions
    forgotten_sub_leaks = detect_forgotten_subscriptions(expenses, merchant_col, 'amount_abs', 'month')
    leaks.extend(forgotten_sub_leaks)
    
    return leaks

def detect_subscription_growth(expenses: pd.DataFrame, merchant_col: str, 
                             amount_col: str, date_col: str) -> List[MoneyLeak]:
    """Detect subscriptions that are growing in cost over time"""
    leaks = []
    
    # Group by merchant and analyze monthly trends
    monthly_merchant = expenses.groupby([merchant_col, 'month'])[amount_col].sum().reset_index()
    
    for merchant in monthly_merchant[merchant_col].unique():
        merchant_data = monthly_merchant[monthly_merchant[merchant_col] == merchant].sort_values('month')
        
        if len(merchant_data) >= 3:  # Need at least 3 months of data
            amounts = merchant_data[amount_col].values
            
            # Check for consistent growth
            growth_rate = np.polyfit(range(len(amounts)), amounts, 1)[0]
            
            if growth_rate > 500:  # Growing by more than 500 HUF per month
                total_growth = amounts[-1] - amounts[0]
                annual_impact = growth_rate * 12
                
                leaks.append(MoneyLeak(
                    leak_type="Subscription Creep",
                    description=f"Increasing costs at {merchant}",
                    amount=float(amounts[-1]),
                    frequency="Monthly",
                    potential_savings=float(annual_impact),
                    difficulty="Medium",
                    action_items=[
                        f"Review your plan/subscription with {merchant}",
                        "Check if you can downgrade to a cheaper plan",
                        "Look for competitor alternatives",
                        "Cancel if not essential"
                    ],
                    evidence={
                        "merchant": merchant,
                        "growth_rate_monthly": float(growth_rate),
                        "total_growth": float(total_growth),
                        "months_tracked": len(amounts),
                        "amounts_over_time": amounts.tolist()
                    }
                ))
    
    return leaks

def detect_impulse_spending(expenses: pd.DataFrame, amount_col: str, date_col: str, 
                          hour_col: str, weekday_col: str) -> List[MoneyLeak]:
    """Detect patterns of impulse spending (late night, weekend clusters)"""
    leaks = []
    
    # Late night spending (after 10 PM or before 6 AM)
    late_night = expenses[(expenses[hour_col] >= 22) | (expenses[hour_col] <= 6)]
    if len(late_night) > 0:
        late_night_total = late_night[amount_col].sum()
        avg_transaction = late_night[amount_col].mean()
        
        if late_night_total > 10000:  # More than 10k HUF in late night spending
            leaks.append(MoneyLeak(
                leak_type="Impulse Spending",
                description="Late night spending pattern detected",
                amount=float(avg_transaction),
                frequency=f"{len(late_night)} transactions",
                potential_savings=float(late_night_total * 0.5),  # Assume 50% could be avoided
                difficulty="Easy",
                action_items=[
                    "Set spending limits on cards after 10 PM",
                    "Remove payment methods from phone/apps",
                    "Wait 24 hours before non-essential purchases",
                    "Use cash for discretionary spending"
                ],
                evidence={
                    "total_late_night_spending": float(late_night_total),
                    "transaction_count": len(late_night),
                    "avg_transaction": float(avg_transaction),
                    "time_pattern": "Late night (10 PM - 6 AM)"
                }
            ))
    
    # Weekend spending spikes
    weekend_spending = expenses[expenses[weekday_col].isin(['Saturday', 'Sunday'])][amount_col].sum()
    weekday_spending = expenses[~expenses[weekday_col].isin(['Saturday', 'Sunday'])][amount_col].sum()
    
    if weekend_spending > 0 and weekday_spending > 0:
        weekend_ratio = weekend_spending / (weekend_spending + weekday_spending)
        if weekend_ratio > 0.4:  # More than 40% of spending on weekends
            potential_savings = weekend_spending * 0.3  # Assume 30% could be reduced
            
            leaks.append(MoneyLeak(
                leak_type="Weekend Overspending",
                description="Disproportionate weekend spending detected",
                amount=float(weekend_spending),
                frequency="Weekly",
                potential_savings=float(potential_savings),
                difficulty="Medium",
                action_items=[
                    "Set a weekend spending budget",
                    "Plan weekend activities in advance",
                    "Use cash for weekend discretionary spending",
                    "Find free/cheap weekend activities"
                ],
                evidence={
                    "weekend_spending": float(weekend_spending),
                    "weekday_spending": float(weekday_spending),
                    "weekend_percentage": float(weekend_ratio * 100)
                }
            ))
    
    return leaks

def detect_fee_accumulation(expenses: pd.DataFrame, merchant_col: str, 
                          details_col: str, amount_col: str) -> List[MoneyLeak]:
    """Detect accumulating fees that could be avoided"""
    leaks = []
    
    # Combine merchant and details for fee detection
    text_cols = [merchant_col]
    if details_col:
        text_cols.append(details_col)
    
    fee_keywords = ['KÖLTSÉG', 'DÍJ', 'FEE', 'CHARGE', 'CSOMAGDÍJ', 'KÁRTYA', 'ATM', 'FELVÉT']
    
    fee_mask = pd.Series(False, index=expenses.index)
    for col in text_cols:
        if col in expenses.columns:
            for keyword in fee_keywords:
                fee_mask |= expenses[col].str.upper().str.contains(keyword, na=False)
    
    fees = expenses[fee_mask]
    
    if len(fees) > 0:
        total_fees = fees[amount_col].sum()
        monthly_fees = total_fees / expenses['month'].nunique() if expenses['month'].nunique() > 0 else total_fees
        
        if total_fees > 5000:  # More than 5k HUF in fees
            leaks.append(MoneyLeak(
                leak_type="Fee Accumulation",
                description="High banking and service fees detected",
                amount=float(monthly_fees),
                frequency="Monthly",
                potential_savings=float(total_fees * 0.7),  # Assume 70% could be avoided
                difficulty="Easy",
                action_items=[
                    "Switch to a bank with lower fees",
                    "Use bank's own ATMs to avoid fees",
                    "Maintain minimum balance to waive fees",
                    "Negotiate fee waivers with your bank",
                    "Use digital payments instead of cash withdrawals"
                ],
                evidence={
                    "total_fees": float(total_fees),
                    "monthly_average": float(monthly_fees),
                    "fee_transactions": len(fees),
                    "fee_types": fees[merchant_col].value_counts().head(5).to_dict()
                }
            ))
    
    return leaks

def detect_duplicate_charges(expenses: pd.DataFrame, merchant_col: str, 
                           amount_col: str, date_col: str) -> List[MoneyLeak]:
    """Detect potential duplicate charges (same merchant, same amount, close dates)"""
    leaks = []
    
    # Group by merchant and amount
    grouped = expenses.groupby([merchant_col, amount_col])
    
    duplicates = []
    for (merchant, amount), group in grouped:
        if len(group) >= 2:
            # Check if any transactions are within 3 days of each other
            dates = pd.to_datetime(group[date_col]).sort_values()
            for i in range(len(dates) - 1):
                if (dates.iloc[i+1] - dates.iloc[i]).days <= 3:
                    duplicates.append({
                        'merchant': merchant,
                        'amount': amount,
                        'dates': [dates.iloc[i], dates.iloc[i+1]],
                        'count': len(group)
                    })
                    break
    
    if duplicates:
        total_potential_duplicates = sum(d['amount'] for d in duplicates)
        
        leaks.append(MoneyLeak(
            leak_type="Duplicate Charges",
            description="Potential duplicate charges detected",
            amount=float(total_potential_duplicates / len(duplicates)),
            frequency="Occasional",
            potential_savings=float(total_potential_duplicates),
            difficulty="Easy",
            action_items=[
                "Review bank statements for duplicate charges",
                "Contact merchants to dispute duplicates",
                "Set up transaction alerts",
                "Check receipts against bank statements"
            ],
            evidence={
                "potential_duplicates": len(duplicates),
                "total_amount": float(total_potential_duplicates),
                "examples": duplicates[:3]  # Show first 3 examples
            }
        ))
    
    return leaks

def detect_weekend_spending(expenses: pd.DataFrame, weekday_col: str, amount_col: str) -> List[MoneyLeak]:
    """Detect excessive weekend spending"""
    # This is handled in impulse_spending, but kept separate for modularity
    return []

def detect_small_frequent_purchases(expenses: pd.DataFrame, merchant_col: str, 
                                  amount_col: str, date_col: str) -> List[MoneyLeak]:
    """Detect merchants where you make many small purchases that add up"""
    leaks = []
    
    # Group by merchant
    merchant_summary = expenses.groupby(merchant_col).agg({
        amount_col: ['sum', 'count', 'mean'],
        date_col: ['min', 'max']
    }).round(2)
    
    merchant_summary.columns = ['total', 'count', 'avg', 'first_date', 'last_date']
    
    # Look for merchants with many small transactions that add up to significant amounts
    small_frequent = merchant_summary[
        (merchant_summary['count'] >= 10) &  # At least 10 transactions
        (merchant_summary['avg'] <= 2000) &  # Average transaction <= 2000 HUF
        (merchant_summary['total'] >= 20000)  # But total >= 20000 HUF
    ].sort_values('total', ascending=False)
    
    for merchant, row in small_frequent.head(5).iterrows():  # Top 5
        monthly_average = row['total'] / max(1, (pd.to_datetime(row['last_date']) - pd.to_datetime(row['first_date'])).days / 30)
        
        leaks.append(MoneyLeak(
            leak_type="Small Frequent Purchases",
            description=f"Many small purchases at {merchant} add up significantly",
            amount=float(row['avg']),
            frequency=f"{row['count']} transactions",
            potential_savings=float(row['total'] * 0.3),  # Assume 30% could be reduced
            difficulty="Medium",
            action_items=[
                f"Set a monthly budget for {merchant}",
                "Batch purchases instead of frequent small ones",
                "Use cash for small purchases to increase awareness",
                "Find alternatives or reduce frequency",
                "Track these purchases separately"
            ],
            evidence={
                "merchant": merchant,
                "total_spent": float(row['total']),
                "transaction_count": int(row['count']),
                "average_transaction": float(row['avg']),
                "monthly_average": float(monthly_average)
            }
        ))
    
    return leaks

def detect_forgotten_subscriptions(expenses: pd.DataFrame, merchant_col: str, 
                                 amount_col: str, month_col: str) -> List[MoneyLeak]:
    """Detect subscriptions that might be forgotten (regular, same amount, no usage indicators)"""
    leaks = []
    
    # Look for very regular payments (same amount, same merchant, monthly)
    monthly_payments = expenses.groupby([merchant_col, month_col])[amount_col].sum().reset_index()
    
    for merchant in monthly_payments[merchant_col].unique():
        merchant_payments = monthly_payments[monthly_payments[merchant_col] == merchant]
        
        if len(merchant_payments) >= 3:  # At least 3 months
            amounts = merchant_payments[amount_col].values
            
            # Check if amounts are very consistent (low variance)
            if len(set(amounts)) <= 2:  # Same amount or at most 2 different amounts
                avg_amount = np.mean(amounts)
                
                # Check if it looks like a subscription (reasonable subscription amount)
                if 500 <= avg_amount <= 15000:  # Between 500 and 15k HUF
                    annual_cost = avg_amount * 12
                    
                    leaks.append(MoneyLeak(
                        leak_type="Potential Forgotten Subscription",
                        description=f"Regular payment to {merchant} - verify if still needed",
                        amount=float(avg_amount),
                        frequency="Monthly",
                        potential_savings=float(annual_cost),
                        difficulty="Easy",
                        action_items=[
                            f"Review if you still use services from {merchant}",
                            "Cancel if not actively using",
                            "Downgrade to cheaper plan if possible",
                            "Set calendar reminder to review annually"
                        ],
                        evidence={
                            "merchant": merchant,
                            "monthly_amount": float(avg_amount),
                            "months_detected": len(merchant_payments),
                            "amount_consistency": "Very consistent" if len(set(amounts)) == 1 else "Mostly consistent"
                        }
                    ))
    
    return leaks