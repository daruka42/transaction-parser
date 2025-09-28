#!/usr/bin/env python3
"""
Generate a comprehensive HTML dashboard for transaction analysis
"""

import os
import json
import base64
from datetime import datetime
from io import BytesIO
import pandas as pd
import matplotlib.pyplot as plt
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import plotly.offline as pyo
from typing import Dict, List, Any
from money_leak_detector import MoneyLeak
from recommendations import Recommendation

def generate_html_dashboard(df: pd.DataFrame, analysis_data: Dict[str, Any], 
                          money_leaks: List[MoneyLeak], recommendations: Dict[str, List[Recommendation]], 
                          outdir: str, mapping: Dict[str, str] = None):
    """Generate a comprehensive HTML dashboard with interactive elements"""
    
    os.makedirs(outdir, exist_ok=True)
    
    # Generate all the interactive plots
    plots_html = generate_interactive_plots(df, analysis_data, mapping)
    
    # Generate money leaks section
    money_leaks_html = generate_money_leaks_html(money_leaks)
    
    # Generate recommendations section
    recommendations_html = generate_recommendations_html(recommendations)
    
    # Generate insights section
    insights_html = generate_insights_html(analysis_data, money_leaks)
    
    # Generate detailed tables
    tables_html = generate_tables_html(analysis_data)
    
    # Calculate key metrics
    total_income = analysis_data.get('total_income', 0)
    total_expenses = analysis_data.get('total_expenses', 0)
    net = total_income - total_expenses
    savings_rate = (net / total_income * 100) if total_income > 0 else 0
    
    # Calculate average daily spend
    date_range = analysis_data.get('date_range_days', 30)
    avg_daily_spend = total_expenses / date_range if date_range > 0 else 0
    
    # Total potential savings from leaks
    total_leak_savings = sum(leak.potential_savings for leak in money_leaks)
    
    # Generate the HTML
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>💰 Financial Analysis Dashboard</title>
        <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
        <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
        <style>
            * {{ margin: 0; padding: 0; box-sizing: border-box; }}
            body {{ 
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                color: #333;
            }}
            .container {{ 
                max-width: 1400px; 
                margin: 0 auto; 
                padding: 20px;
            }}
            .header {{
                background: rgba(255,255,255,0.95);
                padding: 30px;
                border-radius: 15px;
                margin-bottom: 30px;
                text-align: center;
                box-shadow: 0 10px 30px rgba(0,0,0,0.1);
            }}
            .header h1 {{
                font-size: 2.5em;
                margin-bottom: 10px;
                background: linear-gradient(45deg, #667eea, #764ba2);
                -webkit-background-clip: text;
                -webkit-text-fill-color: transparent;
                background-clip: text;
            }}
            .card {{ 
                background: rgba(255,255,255,0.95); 
                padding: 25px; 
                margin: 20px 0; 
                border-radius: 15px; 
                box-shadow: 0 10px 30px rgba(0,0,0,0.1);
                backdrop-filter: blur(10px);
            }}
            .metrics-grid {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 20px;
                margin: 20px 0;
            }}
            .metric {{ 
                text-align: center; 
                padding: 20px;
                background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
                border-radius: 10px;
                color: white;
                box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            }}
            .metric-value {{ 
                font-size: 2.2em; 
                font-weight: bold; 
                margin-bottom: 5px;
            }}
            .metric-label {{ 
                font-size: 0.9em; 
                opacity: 0.9;
            }}
            .metric.positive {{ background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%); }}
            .metric.negative {{ background: linear-gradient(135deg, #fa709a 0%, #fee140 100%); }}
            .metric.neutral {{ background: linear-gradient(135deg, #a8edea 0%, #fed6e3 100%); color: #333; }}
            
            .alert {{ 
                padding: 15px; 
                margin: 15px 0; 
                border-radius: 8px; 
                border-left: 5px solid;
            }}
            .alert-warning {{ 
                background: #fff3cd; 
                border-color: #ffc107; 
                color: #856404;
            }}
            .alert-success {{ 
                background: #d4edda; 
                border-color: #28a745; 
                color: #155724;
            }}
            .alert-danger {{ 
                background: #f8d7da; 
                border-color: #dc3545; 
                color: #721c24;
            }}
            .alert-info {{ 
                background: #d1ecf1; 
                border-color: #17a2b8; 
                color: #0c5460;
            }}
            
            .chart-container {{ 
                height: 500px; 
                margin: 20px 0; 
                border-radius: 10px;
                overflow: hidden;
            }}
            .chart-small {{ height: 350px; }}
            
            .leak-item {{
                background: #fff5f5;
                border: 1px solid #fed7d7;
                border-radius: 8px;
                padding: 15px;
                margin: 10px 0;
                border-left: 5px solid #e53e3e;
            }}
            .leak-header {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 10px;
            }}
            .leak-type {{
                font-weight: bold;
                color: #e53e3e;
            }}
            .leak-amount {{
                font-size: 1.2em;
                font-weight: bold;
                color: #2d3748;
            }}
            .leak-actions {{
                margin-top: 10px;
            }}
            .leak-actions ul {{
                margin-left: 20px;
            }}
            .leak-actions li {{
                margin: 5px 0;
                color: #4a5568;
            }}
            
            .recommendation {{
                background: #f0fff4;
                border: 1px solid #9ae6b4;
                border-radius: 8px;
                padding: 15px;
                margin: 10px 0;
                border-left: 5px solid #38a169;
            }}
            .rec-header {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 10px;
            }}
            .rec-title {{
                font-weight: bold;
                color: #38a169;
            }}
            .rec-savings {{
                font-size: 1.1em;
                font-weight: bold;
                color: #2d3748;
            }}
            .rec-difficulty {{
                display: inline-block;
                padding: 3px 8px;
                border-radius: 12px;
                font-size: 0.8em;
                font-weight: bold;
            }}
            .difficulty-easy {{ background: #c6f6d5; color: #22543d; }}
            .difficulty-medium {{ background: #feebc8; color: #7b341e; }}
            .difficulty-hard {{ background: #fed7d7; color: #742a2a; }}
            
            table {{ 
                width: 100%; 
                border-collapse: collapse; 
                margin: 20px 0;
                background: white;
                border-radius: 8px;
                overflow: hidden;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }}
            th, td {{ 
                padding: 12px; 
                text-align: left; 
                border-bottom: 1px solid #e2e8f0;
            }}
            th {{ 
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                font-weight: 600;
            }}
            tr:hover {{ background: #f7fafc; }}
            
            .tabs {{
                display: flex;
                background: #f7fafc;
                border-radius: 8px;
                padding: 5px;
                margin-bottom: 20px;
            }}
            .tab {{
                flex: 1;
                padding: 10px 20px;
                text-align: center;
                background: transparent;
                border: none;
                border-radius: 5px;
                cursor: pointer;
                font-weight: 500;
                transition: all 0.3s ease;
            }}
            .tab.active {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
            }}
            .tab-content {{
                display: none;
            }}
            .tab-content.active {{
                display: block;
            }}
            
            .summary-grid {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
                gap: 20px;
                margin: 20px 0;
            }}
            
            @media (max-width: 768px) {{
                .container {{ padding: 10px; }}
                .metrics-grid {{ grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }}
                .metric {{ padding: 15px; }}
                .metric-value {{ font-size: 1.8em; }}
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <!-- Header -->
            <div class="header">
                <h1><i class="fas fa-chart-line"></i> Financial Analysis Dashboard</h1>
                <p>Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                <p>Analysis Period: {analysis_data.get('date_range', 'Unknown')}</p>
            </div>
            
            <!-- Key Metrics -->
            <div class="card">
                <h2><i class="fas fa-tachometer-alt"></i> Key Financial Metrics</h2>
                <div class="metrics-grid">
                    <div class="metric positive">
                        <div class="metric-value">{total_income:,.0f} HUF</div>
                        <div class="metric-label"><i class="fas fa-arrow-up"></i> Total Income</div>
                    </div>
                    <div class="metric negative">
                        <div class="metric-value">{total_expenses:,.0f} HUF</div>
                        <div class="metric-label"><i class="fas fa-arrow-down"></i> Total Expenses</div>
                    </div>
                    <div class="metric {'positive' if net > 0 else 'negative'}">
                        <div class="metric-value">{net:,.0f} HUF</div>
                        <div class="metric-label"><i class="fas fa-balance-scale"></i> Net (Income - Expenses)</div>
                    </div>
                    <div class="metric {'positive' if savings_rate > 20 else 'negative' if savings_rate < 10 else 'neutral'}">
                        <div class="metric-value">{savings_rate:.1f}%</div>
                        <div class="metric-label"><i class="fas fa-piggy-bank"></i> Savings Rate</div>
                    </div>
                    <div class="metric neutral">
                        <div class="metric-value">{avg_daily_spend:,.0f} HUF</div>
                        <div class="metric-label"><i class="fas fa-calendar-day"></i> Avg Daily Spend</div>
                    </div>
                    <div class="metric {'positive' if total_leak_savings > 0 else 'neutral'}">
                        <div class="metric-value">{total_leak_savings:,.0f} HUF</div>
                        <div class="metric-label"><i class="fas fa-plug"></i> Potential Leak Savings</div>
                    </div>
                </div>
            </div>
            
            <!-- Money Leaks Alert -->
            <div class="card">
                <h2><i class="fas fa-exclamation-triangle"></i> Money Leaks Detected ({len(money_leaks)} found)</h2>
                {money_leaks_html}
            </div>
            
            <!-- Interactive Charts -->
            <div class="card">
                <h2><i class="fas fa-chart-pie"></i> Spending Analysis</h2>
                <div class="tabs">
                    <button class="tab active" onclick="showTab('overview')">Overview</button>
                    <button class="tab" onclick="showTab('trends')">Trends</button>
                    <button class="tab" onclick="showTab('patterns')">Patterns</button>
                </div>
                
                <div id="overview" class="tab-content active">
                    {plots_html['overview']}
                </div>
                <div id="trends" class="tab-content">
                    {plots_html['trends']}
                </div>
                <div id="patterns" class="tab-content">
                    {plots_html['patterns']}
                </div>
            </div>
            
            <!-- Actionable Insights -->
            <div class="card">
                <h2><i class="fas fa-lightbulb"></i> Actionable Recommendations</h2>
                {recommendations_html}
            </div>
            
            <!-- Key Insights -->
            <div class="card">
                <h2><i class="fas fa-brain"></i> Key Insights</h2>
                {insights_html}
            </div>
            
            <!-- Detailed Tables -->
            <div class="card">
                <h2><i class="fas fa-table"></i> Detailed Breakdown</h2>
                {tables_html}
            </div>
        </div>
        
        <script>
            function showTab(tabName) {{
                // Hide all tab contents
                const contents = document.querySelectorAll('.tab-content');
                contents.forEach(content => content.classList.remove('active'));
                
                // Remove active class from all tabs
                const tabs = document.querySelectorAll('.tab');
                tabs.forEach(tab => tab.classList.remove('active'));
                
                // Show selected tab content
                document.getElementById(tabName).classList.add('active');
                
                // Add active class to clicked tab
                event.target.classList.add('active');
            }}
            
            // Initialize charts after page load
            window.addEventListener('load', function() {{
                // Trigger resize to ensure plots render correctly
                setTimeout(() => {{
                    window.dispatchEvent(new Event('resize'));
                }}, 100);
            }});
        </script>
    </body>
    </html>
    """
    
    # Save the HTML file
    html_file = os.path.join(outdir, 'financial_dashboard.html')
    with open(html_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"✅ Dashboard generated: {html_file}")
    return html_file

def generate_interactive_plots(df: pd.DataFrame, analysis_data: Dict[str, Any], mapping: Dict[str, str] = None) -> Dict[str, str]:
    """Generate interactive Plotly charts"""
    
    plots = {'overview': '', 'trends': '', 'patterns': ''}
    
    by_category = analysis_data.get('by_category', pd.Series())
    by_month = analysis_data.get('by_month', pd.Series())
    by_merchant = analysis_data.get('by_merchant', pd.Series())
    
    # Overview plots
    overview_plots = []
    
    # 1. Spending by Category (Treemap)
    if not by_category.empty:
        fig_treemap = go.Figure(go.Treemap(
            labels=by_category.index,
            values=by_category.values,
            parents=[""] * len(by_category),
            textinfo="label+value+percent parent",
            texttemplate="<b>%{label}</b><br>%{value:,.0f} HUF<br>%{percentParent}",
            hovertemplate="<b>%{label}</b><br>Amount: %{value:,.0f} HUF<br>Percentage: %{percentParent}<extra></extra>",
        ))
        fig_treemap.update_layout(
            title="💰 Spending by Category (Treemap)",
            font_size=12,
            height=400
        )
        overview_plots.append(pyo.plot(fig_treemap, output_type='div', include_plotlyjs=False))
    
    # 2. Top Merchants (Horizontal Bar)
    if not by_merchant.empty:
        top_merchants = by_merchant.head(15)
        fig_merchants = go.Figure(go.Bar(
            y=top_merchants.index,
            x=top_merchants.values,
            orientation='h',
            marker_color='rgba(102, 126, 234, 0.8)',
            text=[f"{val:,.0f} HUF" for val in top_merchants.values],
            textposition='auto',
        ))
        fig_merchants.update_layout(
            title="🏪 Top 15 Merchants by Spending",
            xaxis_title="Amount (HUF)",
            yaxis_title="Merchant",
            height=500,
            margin=dict(l=200)
        )
        overview_plots.append(pyo.plot(fig_merchants, output_type='div', include_plotlyjs=False))
    
    plots['overview'] = '<div class="summary-grid">' + ''.join(f'<div class="chart-container">{plot}</div>' for plot in overview_plots) + '</div>'
    
    # Trends plots
    trends_plots = []
    
    # 1. Monthly Spending Trend
    if not by_month.empty:
        fig_monthly = go.Figure()
        fig_monthly.add_trace(go.Scatter(
            x=[str(month) for month in by_month.index],
            y=by_month.values,
            mode='lines+markers',
            name='Monthly Spending',
            line=dict(color='rgba(102, 126, 234, 0.8)', width=3),
            marker=dict(size=8),
            text=[f"{val:,.0f} HUF" for val in by_month.values],
            hovertemplate="<b>%{x}</b><br>Spending: %{y:,.0f} HUF<extra></extra>"
        ))
        
        # Add average line
        avg_spending = by_month.mean()
        fig_monthly.add_hline(
            y=avg_spending, 
            line_dash="dash", 
            line_color="red",
            annotation_text=f"Average: {avg_spending:,.0f} HUF"
        )
        
        fig_monthly.update_layout(
            title="📈 Monthly Spending Trend",
            xaxis_title="Month",
            yaxis_title="Amount (HUF)",
            height=400
        )
        trends_plots.append(pyo.plot(fig_monthly, output_type='div', include_plotlyjs=False))
    
    # 2. Category Trends Over Time
    if 'expenses' in analysis_data and not analysis_data['expenses'].empty:
        expenses = analysis_data['expenses']
        if 'category_high' in expenses.columns and 'month' in expenses.columns:
            pivot = expenses.pivot_table(
                values='amount_abs', 
                index='month', 
                columns='category_high', 
                aggfunc='sum', 
                fill_value=0
            )
            
            # Get top 6 categories
            top_cats = by_category.head(6).index
            pivot_top = pivot[[col for col in pivot.columns if col in top_cats]]
            
            fig_cat_trends = go.Figure()
            colors = px.colors.qualitative.Set3
            
            for i, category in enumerate(pivot_top.columns):
                fig_cat_trends.add_trace(go.Scatter(
                    x=[str(month) for month in pivot_top.index],
                    y=pivot_top[category],
                    mode='lines+markers',
                    name=category,
                    line=dict(color=colors[i % len(colors)], width=2),
                    marker=dict(size=6),
                    hovertemplate=f"<b>{category}</b><br>%{{x}}<br>%{{y:,.0f}} HUF<extra></extra>"
                ))
            
            fig_cat_trends.update_layout(
                title="📊 Category Spending Trends",
                xaxis_title="Month",
                yaxis_title="Amount (HUF)",
                height=400,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            trends_plots.append(pyo.plot(fig_cat_trends, output_type='div', include_plotlyjs=False))
    
    plots['trends'] = '<div class="summary-grid">' + ''.join(f'<div class="chart-container">{plot}</div>' for plot in trends_plots) + '</div>'
    
    # Patterns plots
    patterns_plots = []
    
    # 1. Weekday Spending Pattern
    if 'expenses' in analysis_data and not analysis_data['expenses'].empty:
        expenses = analysis_data['expenses']
        if 'weekday' in expenses.columns:
            weekday_spending = expenses.groupby('weekday')['amount_abs'].sum()
            weekday_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            weekday_spending = weekday_spending.reindex([day for day in weekday_order if day in weekday_spending.index])
            
            fig_weekday = go.Figure(go.Bar(
                x=weekday_spending.index,
                y=weekday_spending.values,
                marker_color=['rgba(102, 126, 234, 0.8)' if day not in ['Saturday', 'Sunday'] 
                             else 'rgba(255, 99, 132, 0.8)' for day in weekday_spending.index],
                text=[f"{val:,.0f}" for val in weekday_spending.values],
                textposition='auto',
            ))
            fig_weekday.update_layout(
                title="📅 Spending by Day of Week",
                xaxis_title="Day",
                yaxis_title="Amount (HUF)",
                height=400
            )
            patterns_plots.append(pyo.plot(fig_weekday, output_type='div', include_plotlyjs=False))
    
    # 2. Transaction Amount Distribution
    if 'expenses' in analysis_data and not analysis_data['expenses'].empty:
        expenses = analysis_data['expenses']
        amounts = expenses['amount_abs'].values
        
        fig_hist = go.Figure(go.Histogram(
            x=amounts,
            nbinsx=50,
            marker_color='rgba(102, 126, 234, 0.7)',
            hovertemplate="Range: %{x}<br>Count: %{y}<extra></extra>"
        ))
        fig_hist.update_layout(
            title="💸 Transaction Amount Distribution",
            xaxis_title="Amount (HUF)",
            yaxis_title="Number of Transactions",
            height=400
        )
        patterns_plots.append(pyo.plot(fig_hist, output_type='div', include_plotlyjs=False))
    
    plots['patterns'] = '<div class="summary-grid">' + ''.join(f'<div class="chart-container">{plot}</div>' for plot in patterns_plots) + '</div>'
    
    return plots

def generate_money_leaks_html(money_leaks: List[MoneyLeak]) -> str:
    """Generate HTML for money leaks section"""
    
    if not money_leaks:
        return '<div class="alert alert-success"><i class="fas fa-check-circle"></i> <strong>Great news!</strong> No significant money leaks detected in your spending patterns.</div>'
    
    # Sort leaks by potential savings (highest first)
    sorted_leaks = sorted(money_leaks, key=lambda x: x.potential_savings, reverse=True)
    
    total_potential_savings = sum(leak.potential_savings for leak in money_leaks)
    
    html = f'''
    <div class="alert alert-warning">
        <i class="fas fa-exclamation-triangle"></i> 
        <strong>Money Leaks Found!</strong> 
        We detected {len(money_leaks)} potential money leaks that could save you up to <strong>{total_potential_savings:,.0f} HUF</strong> annually.
    </div>
    '''
    
    for leak in sorted_leaks:
        difficulty_class = f"difficulty-{leak.difficulty.lower()}"
        
        html += f'''
        <div class="leak-item">
            <div class="leak-header">
                <span class="leak-type"><i class="fas fa-leak"></i> {leak.leak_type}</span>
                <span class="leak-amount">💰 {leak.potential_savings:,.0f} HUF/year</span>
            </div>
            <p><strong>Issue:</strong> {leak.description}</p>
            <p><strong>Current Impact:</strong> {leak.amount:,.0f} HUF ({leak.frequency})</p>
            <p><strong>Difficulty:</strong> <span class="rec-difficulty {difficulty_class}">{leak.difficulty}</span></p>
            
            <div class="leak-actions">
                <strong><i class="fas fa-tasks"></i> Action Items:</strong>
                <ul>
        '''
        
        for action in leak.action_items:
            html += f'<li>{action}</li>'
        
        html += '''
                </ul>
            </div>
        </div>
        '''
    
    return html

def generate_recommendations_html(recommendations: Dict[str, List[Recommendation]]) -> str:
    """Generate HTML for recommendations section"""
    
    html = '<div class="tabs">'
    tabs = ['quick_wins', 'medium_term', 'long_term', 'emergency']
    tab_labels = {
        'quick_wins': '🚀 Quick Wins',
        'medium_term': '📈 Medium Term',
        'long_term': '🎯 Long Term',
        'emergency': '🚨 Emergency'
    }
    
    for i, tab in enumerate(tabs):
        active_class = 'active' if i == 0 else ''
        count = len(recommendations.get(tab, []))
        html += f'<button class="tab {active_class}" onclick="showRecTab(\'{tab}\')">{tab_labels[tab]} ({count})</button>'
    
    html += '</div>'
    
    for i, tab in enumerate(tabs):
        active_class = 'active' if i == 0 else ''
        recs = recommendations.get(tab, [])
        
        html += f'<div id="rec-{tab}" class="tab-content {active_class}">'
        
        if not recs:
            html += f'<div class="alert alert-info"><i class="fas fa-info-circle"></i> No {tab_labels[tab].lower()} recommendations at this time.</div>'
        else:
            total_savings = sum(rec.potential_savings for rec in recs)
            html += f'<div class="alert alert-info"><i class="fas fa-info-circle"></i> <strong>{len(recs)} recommendations</strong> with potential savings of <strong>{total_savings:,.0f} HUF</strong></div>'
            
            for rec in recs:
                difficulty_class = f"difficulty-{rec.difficulty.lower()}"
                
                html += f'''
                <div class="recommendation">
                    <div class="rec-header">
                        <span class="rec-title"><i class="fas fa-lightbulb"></i> {rec.title}</span>
                        <span class="rec-savings">💰 {rec.potential_savings:,.0f} HUF</span>
                    </div>
                    <p><strong>Description:</strong> {rec.description}</p>
                    <p><strong>Timeframe:</strong> {rec.timeframe} | <strong>Difficulty:</strong> <span class="rec-difficulty {difficulty_class}">{rec.difficulty}</span></p>
                    
                    <div class="leak-actions">
                        <strong><i class="fas fa-list-check"></i> Action Steps:</strong>
                        <ul>
                '''
                
                for step in rec.action_steps:
                    html += f'<li>{step}</li>'
                
                html += '''
                        </ul>
                    </div>
                </div>
                '''
        
        html += '</div>'
    
    # Add JavaScript for recommendation tabs
    html += '''
    <script>
        function showRecTab(tabName) {
            // Hide all recommendation tab contents
            const contents = document.querySelectorAll('[id^="rec-"]');
            contents.forEach(content => content.classList.remove('active'));
            
            // Show selected tab content
            document.getElementById('rec-' + tabName).classList.add('active');
        }
    </script>
    '''
    
    return html

def generate_insights_html(analysis_data: Dict[str, Any], money_leaks: List[MoneyLeak]) -> str:
    """Generate key insights section"""
    
    insights = []
    
    # Savings rate insight
    savings_rate = analysis_data.get('savings_rate', 0)
    if savings_rate is not None:
        if savings_rate < 0:
            insights.append({
                'type': 'danger',
                'icon': 'fas fa-exclamation-triangle',
                'title': 'Negative Savings Rate',
                'text': f'You\'re spending more than you earn ({savings_rate*100:.1f}%). This is unsustainable and requires immediate action.'
            })
        elif savings_rate < 0.1:
            insights.append({
                'type': 'warning',
                'icon': 'fas fa-exclamation-circle',
                'title': 'Low Savings Rate',
                'text': f'Your savings rate is {savings_rate*100:.1f}%. Aim for at least 20% to build financial security.'
            })
        elif savings_rate >= 0.3:
            insights.append({
                'type': 'success',
                'icon': 'fas fa-trophy',
                'title': 'Excellent Savings Rate',
                'text': f'Outstanding! Your {savings_rate*100:.1f}% savings rate puts you ahead of most people.'
            })
    
    # Top spending category insight
    by_category = analysis_data.get('by_category', pd.Series())
    if not by_category.empty:
        top_category = by_category.index[0]
        top_amount = by_category.iloc[0]
        total_spending = by_category.sum()
        percentage = (top_amount / total_spending) * 100
        
        insights.append({
            'type': 'info',
            'icon': 'fas fa-chart-pie',
            'title': f'Top Spending: {top_category}',
            'text': f'{top_category} accounts for {percentage:.1f}% of your spending ({top_amount:,.0f} HUF). Consider if this allocation aligns with your priorities.'
        })
    
    # Money leaks insight
    if money_leaks:
        total_leak_savings = sum(leak.potential_savings for leak in money_leaks)
        easy_fixes = [leak for leak in money_leaks if leak.difficulty == 'Easy']
        
        if easy_fixes:
            easy_savings = sum(leak.potential_savings for leak in easy_fixes)
            insights.append({
                'type': 'warning',
                'icon': 'fas fa-tools',
                'title': 'Easy Money Leak Fixes Available',
                'text': f'{len(easy_fixes)} easy fixes could save you {easy_savings:,.0f} HUF annually with minimal effort.'
            })
    
    # Monthly trend insight
    by_month = analysis_data.get('by_month', pd.Series())
    if len(by_month) >= 3:
        recent_months = by_month.tail(3)
        trend = 'increasing' if recent_months.iloc[-1] > recent_months.iloc[0] else 'decreasing'
        change = abs(recent_months.iloc[-1] - recent_months.iloc[0])
        
        if change > 10000:  # Significant change
            insights.append({
                'type': 'info',
                'icon': 'fas fa-trending-up' if trend == 'increasing' else 'fas fa-trending-down',
                'title': f'Spending Trend: {trend.title()}',
                'text': f'Your spending has been {trend} by {change:,.0f} HUF over the last 3 months.'
            })
    
    # Generate HTML
    html = ''
    for insight in insights:
        html += f'''
        <div class="alert alert-{insight['type']}">
            <i class="{insight['icon']}"></i> 
            <strong>{insight['title']}:</strong> {insight['text']}
        </div>
        '''
    
    if not insights:
        html = '<div class="alert alert-info"><i class="fas fa-info-circle"></i> <strong>Analysis Complete:</strong> Your spending patterns look reasonable overall.</div>'
    
    return html

# Fix the formatting issue in the generate_tables_html function around line 862

def generate_tables_html(analysis_data: Dict[str, Any]) -> str:
    """Generate detailed tables section"""
    
    html = '<div class="tabs">'
    html += '<button class="tab active" onclick="showTableTab(\'categories\')">📊 Categories</button>'
    html += '<button class="tab" onclick="showTableTab(\'merchants\')">🏪 Merchants</button>'
    html += '<button class="tab" onclick="showTableTab(\'monthly\')">📅 Monthly</button>'
    html += '<button class="tab" onclick="showTableTab(\'recurring\')">🔄 Recurring</button>'
    html += '</div>'
    
    # Categories table
    by_category = analysis_data.get('by_category', pd.Series())
    html += '<div id="table-categories" class="tab-content active">'
    if not by_category.empty:
        total = by_category.sum()
        html += '<table><thead><tr><th>Category</th><th>Amount (HUF)</th><th>Percentage</th><th>Transactions</th></tr></thead><tbody>'
        
        # Get transaction counts if available
        expenses = analysis_data.get('expenses', pd.DataFrame())
        if not expenses.empty and 'category_high' in expenses.columns:
            category_counts = expenses['category_high'].value_counts()
        else:
            category_counts = pd.Series()
        
        for category, amount in by_category.head(15).items():
            percentage = (amount / total) * 100
            count = category_counts.get(category, 'N/A')
            html += f'<tr><td>{category}</td><td>{amount:,.0f}</td><td>{percentage:.1f}%</td><td>{count}</td></tr>'
        html += '</tbody></table>'
    else:
        html += '<p>No category data available.</p>'
    html += '</div>'
    
    # Merchants table
    by_merchant = analysis_data.get('by_merchant', pd.Series())
    html += '<div id="table-merchants" class="tab-content">'
    if not by_merchant.empty:
        html += '<table><thead><tr><th>Merchant</th><th>Amount (HUF)</th><th>Transactions</th><th>Avg per Transaction</th></tr></thead><tbody>'
        
        # Get transaction counts and averages
        expenses = analysis_data.get('expenses', pd.DataFrame())
        if not expenses.empty and 'merchant_norm' in expenses.columns:
            merchant_stats = expenses.groupby('merchant_norm')['amount_abs'].agg(['sum', 'count', 'mean'])
        else:
            merchant_stats = pd.DataFrame()
        
        for merchant, amount in by_merchant.head(20).items():
            if not merchant_stats.empty and merchant in merchant_stats.index:
                count = merchant_stats.loc[merchant, 'count']
                avg = merchant_stats.loc[merchant, 'mean']
                avg_str = f"{avg:,.0f}" if pd.notna(avg) else "N/A"
            else:
                count = 'N/A'
                avg_str = 'N/A'
            
            html += f'<tr><td>{merchant[:50]}{"..." if len(merchant) > 50 else ""}</td><td>{amount:,.0f}</td><td>{count}</td><td>{avg_str}</td></tr>'
        html += '</tbody></table>'
    else:
        html += '<p>No merchant data available.</p>'
    html += '</div>'
    
    # Monthly table
    by_month = analysis_data.get('by_month', pd.Series())
    html += '<div id="table-monthly" class="tab-content">'
    if not by_month.empty:
        html += '<table><thead><tr><th>Month</th><th>Amount (HUF)</th><th>Change from Previous</th><th>% Change</th></tr></thead><tbody>'
        
        prev_amount = None
        for month, amount in by_month.items():
            if prev_amount is not None:
                change = amount - prev_amount
                pct_change = (change / prev_amount) * 100 if prev_amount != 0 else 0
                change_str = f'{change:+,.0f}'
                pct_str = f'{pct_change:+.1f}%'
            else:
                change_str = 'N/A'
                pct_str = 'N/A'
            
            html += f'<tr><td>{month}</td><td>{amount:,.0f}</td><td>{change_str}</td><td>{pct_str}</td></tr>'
            prev_amount = amount
        html += '</tbody></table>'
    else:
        html += '<p>No monthly data available.</p>'
    html += '</div>'
    
    # Recurring charges table
    recurring = analysis_data.get('recurring', pd.DataFrame())
    html += '<div id="table-recurring" class="tab-content">'
    if not recurring.empty:
        html += '<table><thead><tr><th>Merchant</th><th>Approx Amount</th><th>Months Seen</th><th>Total Transactions</th><th>Total Amount</th></tr></thead><tbody>'
        for _, row in recurring.head(20).iterrows():
            merchant = str(row.get("merchant_norm", row.get("merchant", "Unknown")))[:50]
            amt_round = row.get("amt_round", row.get("amount_approx", 0))
            months_seen = row.get("months_seen", 0)
            tx_count = row.get("tx_count", row.get("transactions", 0))
            total = row.get("total", 0)
            
            html += f'''<tr>
                <td>{merchant}</td>
                <td>{amt_round:,.0f}</td>
                <td>{months_seen}</td>
                <td>{tx_count}</td>
                <td>{total:,.0f}</td>
            </tr>'''
        html += '</tbody></table>'
    else:
        html += '<p>No recurring charges detected.</p>'
    html += '</div>'
    
    # Add JavaScript for table tabs
    html += '''
    <script>
        function showTableTab(tabName) {
            // Hide all table tab contents
            const contents = document.querySelectorAll('[id^="table-"]');
            contents.forEach(content => content.classList.remove('active'));
            
            // Show selected tab content
            document.getElementById('table-' + tabName).classList.add('active');
        }
    </script>
    '''
    
    return html