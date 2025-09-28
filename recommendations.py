#!/usr/bin/env python3
"""
Generate specific, actionable financial recommendations
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Any, Tuple
from money_leak_detector import MoneyLeak

class Recommendation:
    def __init__(self, category: str, title: str, description: str, 
                 potential_savings: float, difficulty: str, timeframe: str,
                 action_steps: List[str], priority: int):
        self.category = category
        self.title = title
        self.description = description
        self.potential_savings = potential_savings
        self.difficulty = difficulty
        self.timeframe = timeframe
        self.action_steps = action_steps
        self.priority = priority

def generate_recommendations(df: pd.DataFrame, money_leaks: List[MoneyLeak], 
                           spending_analysis: Dict[str, Any]) -> Dict[str, List[Recommendation]]:
    """Generate personalized recommendations based on spending patterns and detected leaks"""
    
    recommendations = {
        'quick_wins': [],
        'medium_term': [],
        'long_term': [],
        'emergency': []
    }
    
    # Quick wins from money leaks
    quick_wins = generate_quick_wins_from_leaks(money_leaks)
    recommendations['quick_wins'].extend(quick_wins)
    
    # Category-based recommendations
    category_recs = generate_category_recommendations(spending_analysis)
    for timeframe, recs in category_recs.items():
        recommendations[timeframe].extend(recs)
    
    # Savings rate recommendations
    savings_recs = generate_savings_recommendations(spending_analysis)
    recommendations['medium_term'].extend(savings_recs)
    
    # Emergency fund recommendations
    emergency_recs = generate_emergency_recommendations(spending_analysis)
    recommendations['emergency'].extend(emergency_recs)
    
    # Sort by priority and potential savings
    for timeframe in recommendations:
        recommendations[timeframe].sort(key=lambda x: (x.priority, -x.potential_savings))
    
    return recommendations

def generate_quick_wins_from_leaks(money_leaks: List[MoneyLeak]) -> List[Recommendation]:
    """Convert money leaks into quick win recommendations"""
    quick_wins = []
    
    for leak in money_leaks:
        if leak.difficulty == "Easy":
            quick_wins.append(Recommendation(
                category="Money Leak Fix",
                title=f"Fix {leak.leak_type}",
                description=leak.description,
                potential_savings=leak.potential_savings,
                difficulty=leak.difficulty,
                timeframe="1-2 weeks",
                action_steps=leak.action_items,
                priority=1 if leak.potential_savings > 50000 else 2
            ))
    
    return quick_wins

def generate_category_recommendations(spending_analysis: Dict[str, Any]) -> Dict[str, List[Recommendation]]:
    """Generate recommendations based on spending category analysis"""
    recs = {'quick_wins': [], 'medium_term': [], 'long_term': []}
    
    by_category = spending_analysis.get('by_category', pd.Series())
    total_spending = by_category.sum()
    
    # High-impact categories (top spending categories)
    top_categories = by_category.head(5)
    
    for category, amount in top_categories.items():
        percentage = (amount / total_spending) * 100 if total_spending > 0 else 0
        
        if category == "Groceries" and percentage > 25:
            recs['quick_wins'].append(Recommendation(
                category="Spending Optimization",
                title="Optimize Grocery Spending",
                description=f"Groceries account for {percentage:.1f}% of spending ({amount:,.0f} HUF)",
                potential_savings=amount * 0.15,  # 15% potential savings
                difficulty="Easy",
                timeframe="2-4 weeks",
                action_steps=[
                    "Plan meals weekly before shopping",
                    "Use grocery store loyalty programs",
                    "Buy generic brands for basic items",
                    "Shop at discount stores (Lidl, Aldi)",
                    "Avoid shopping when hungry",
                    "Use shopping list and stick to it"
                ],
                priority=1
            ))
        
        elif category == "Online Shopping" and percentage > 15:
            recs['medium_term'].append(Recommendation(
                category="Spending Control",
                title="Control Online Shopping",
                description=f"Online shopping is {percentage:.1f}% of spending ({amount:,.0f} HUF)",
                potential_savings=amount * 0.3,  # 30% potential savings
                difficulty="Medium",
                timeframe="1-2 months",
                action_steps=[
                    "Implement 24-hour waiting period for non-essential purchases",
                    "Remove saved payment methods from browsers",
                    "Unsubscribe from promotional emails",
                    "Use wish lists instead of immediate purchases",
                    "Set monthly online shopping budget",
                    "Find free alternatives or borrow items"
                ],
                priority=2
            ))
        
        elif category == "Dining / Food" and percentage > 20:
            recs['quick_wins'].append(Recommendation(
                category="Lifestyle Change",
                title="Reduce Dining Out",
                description=f"Restaurant/takeout spending is {percentage:.1f}% ({amount:,.0f} HUF)",
                potential_savings=amount * 0.4,  # 40% potential savings
                difficulty="Medium",
                timeframe="2-6 weeks",
                action_steps=[
                    "Cook more meals at home",
                    "Meal prep on weekends",
                    "Pack lunch for work",
                    "Limit dining out to special occasions",
                    "Use restaurant deals and coupons",
                    "Choose cheaper restaurant options"
                ],
                priority=1
            ))
        
        elif category == "Subscriptions" and amount > 10000:
            recs['quick_wins'].append(Recommendation(
                category="Subscription Audit",
                title="Audit All Subscriptions",
                description=f"Subscription spending: {amount:,.0f} HUF",
                potential_savings=amount * 0.5,  # 50% potential savings
                difficulty="Easy",
                timeframe="1 week",
                action_steps=[
                    "List all active subscriptions",
                    "Cancel unused subscriptions immediately",
                    "Downgrade premium plans if not fully utilized",
                    "Share family plans with relatives",
                    "Use free alternatives where possible",
                    "Set calendar reminders for annual renewals"
                ],
                priority=1
            ))
    
    return recs

def generate_savings_recommendations(spending_analysis: Dict[str, Any]) -> List[Recommendation]:
    """Generate recommendations to improve savings rate"""
    recs = []
    
    savings_rate = spending_analysis.get('savings_rate', 0)
    total_income = spending_analysis.get('total_income', 0)
    total_expenses = spending_analysis.get('total_expenses', 0)
    
    if savings_rate is not None and savings_rate < 0.1:  # Less than 10% savings rate
        target_savings = total_income * 0.2  # Target 20%
        needed_reduction = target_savings - (total_income - total_expenses)
        
        recs.append(Recommendation(
            category="Savings Goal",
            title="Improve Savings Rate",
            description=f"Current savings rate: {savings_rate*100:.1f}%. Target: 20%",
            potential_savings=needed_reduction,
            difficulty="Medium",
            timeframe="3-6 months",
            action_steps=[
                f"Reduce expenses by {needed_reduction:,.0f} HUF monthly",
                "Automate savings transfers on payday",
                "Use the 50/30/20 rule (50% needs, 30% wants, 20% savings)",
                "Track expenses daily for awareness",
                "Find additional income sources if possible",
                "Start with small savings goals and increase gradually"
            ],
            priority=2
        ))
    
    elif savings_rate is not None and 0.1 <= savings_rate < 0.2:  # 10-20% savings rate
        recs.append(Recommendation(
            category="Savings Optimization",
            title="Optimize Savings Strategy",
            description=f"Good savings rate ({savings_rate*100:.1f}%), but can be improved",
            potential_savings=total_income * 0.05,  # Additional 5% of income
            difficulty="Medium",
            timeframe="2-4 months",
            action_steps=[
                "Increase automated savings by 2-5%",
                "Invest savings in higher-yield accounts",
                "Consider investment options for long-term growth",
                "Review and optimize all major expenses",
                "Set specific savings goals (emergency fund, vacation, etc.)"
            ],
            priority=3
        ))
    
    return recs

def generate_emergency_recommendations(spending_analysis: Dict[str, Any]) -> List[Recommendation]:
    """Generate emergency fund and financial security recommendations"""
    recs = []
    
    monthly_expenses = spending_analysis.get('total_expenses', 0)
    emergency_fund_target = monthly_expenses * 6  # 6 months of expenses
    
    recs.append(Recommendation(
        category="Financial Security",
        title="Build Emergency Fund",
        description="Build 6-month emergency fund for financial security",
        potential_savings=0,  # This is about security, not savings
        difficulty="Hard",
        timeframe="12-24 months",
        action_steps=[
            f"Target emergency fund: {emergency_fund_target:,.0f} HUF",
            "Start with 1-month expense goal, then build up",
            "Keep emergency fund in separate, easily accessible account",
            "Automate small weekly transfers to emergency fund",
            "Use windfalls (bonuses, tax refunds) for emergency fund",
            "Don't touch emergency fund except for true emergencies"
        ],
        priority=1
    ))
    
    return recs

def calculate_potential_savings(recommendations: Dict[str, List[Recommendation]]) -> Dict[str, float]:
    """Calculate total potential savings by timeframe"""
    savings = {}
    
    for timeframe, recs in recommendations.items():
        total = sum(rec.potential_savings for rec in recs)
        savings[timeframe] = total
    
    return savings

def prioritize_recommendations(recommendations: Dict[str, List[Recommendation]], 
                             max_per_category: int = 3) -> Dict[str, List[Recommendation]]:
    """Prioritize and limit recommendations to avoid overwhelming the user"""
    prioritized = {}
    
    for timeframe, recs in recommendations.items():
        # Sort by priority (lower number = higher priority) and potential savings
        sorted_recs = sorted(recs, key=lambda x: (x.priority, -x.potential_savings))
        prioritized[timeframe] = sorted_recs[:max_per_category]
    
    return prioritized