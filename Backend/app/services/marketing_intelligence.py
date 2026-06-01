"""
Marketing Intelligence Service
Provides professional marketing domain knowledge for campaign timing and budget allocation.
"""
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import re


def get_campaign_timing_recommendations(week: str, upcoming_holidays: List[Dict]) -> Dict:
    """
    Determine optimal campaign timing based on marketing best practices:
    - Brand Awareness: 6-8 weeks before major events
    - Sales Performance: 2-4 weeks before events
    - Retargeting: 1-2 weeks before events
    """
    year, week_num = week.split("-W")
    year_int = int(year)
    week_int = int(week_num)
    
    # Current week start date
    current_date = datetime.fromisocalendar(year_int, week_int, 1)
    
    recommendations = {
        "brand_awareness": [],
        "sales_performance": [],
        "retargeting": [],
        "rationale": []
    }
    
    for holiday in upcoming_holidays:
        holiday_date = datetime(year_int, holiday["month"], holiday["day"])
        weeks_until = (holiday_date - current_date).days // 7
        
        if 6 <= weeks_until <= 8:
            recommendations["brand_awareness"].append({
                "event": holiday["name"],
                "weeks_until": weeks_until,
                "action": f"Launch brand awareness campaign for {holiday['name']}",
                "budget_split": "40-50% of holiday budget",
                "channels": ["Meta", "Google Display", "YouTube"]
            })
            recommendations["rationale"].append(
                f"🎯 {holiday['name']} is {weeks_until} weeks away - optimal time for brand awareness campaigns. "
                f"Focus on reach and impressions to build anticipation."
            )
        
        elif 2 <= weeks_until <= 4:
            recommendations["sales_performance"].append({
                "event": holiday["name"],
                "weeks_until": weeks_until,
                "action": f"Activate sales performance campaign for {holiday['name']}",
                "budget_split": "30-40% of holiday budget",
                "channels": ["Google Ads", "Meta Conversion", "Shopping Ads"]
            })
            recommendations["rationale"].append(
                f"🛍️ {holiday['name']} is {weeks_until} weeks away - ideal window for conversion-focused campaigns. "
                f"Increase spend on high-intent keywords and product ads."
            )
        
        elif 1 <= weeks_until <= 2:
            recommendations["retargeting"].append({
                "event": holiday["name"],
                "weeks_until": weeks_until,
                "action": f"Intensify retargeting for {holiday['name']}",
                "budget_split": "10-20% of holiday budget",
                "channels": ["Meta Retargeting", "Google Remarketing", "Email"]
            })
            recommendations["rationale"].append(
                f"🔥 {holiday['name']} is {weeks_until} weeks away - final push with retargeting. "
                f"Target warm audiences who showed interest but haven't converted."
            )
    
    return recommendations


def get_seasonal_insights(week: str) -> Dict:
    """Get seasonal patterns and market conditions for the given week."""
    year, week_num = week.split("-W")
    week_int = int(week_num)
    
    insights = {
        "season": "",
        "market_conditions": "",
        "recommended_strategies": [],
        "cpm_trends": "",
        "competition_level": ""
    }
    
    # Holiday Peak Season (November - Early January)
    if week_int >= 48 or week_int <= 2:
        insights["season"] = "Holiday Peak"
        insights["market_conditions"] = "High competition, elevated CPMs, peak consumer spending"
        insights["recommended_strategies"] = [
            "Increase budgets 20-30% to maintain impression share",
            "Focus on limited edition and gift sets",
            "Leverage urgency messaging (last-minute gifts, shipping deadlines)",
            "Prioritize retargeting of warm audiences over cold prospecting"
        ]
        insights["cpm_trends"] = "200-300% higher than baseline"
        insights["competition_level"] = "Very High"
    
    # Q1 Recovery (January - February)
    elif 3 <= week_int <= 8:
        insights["season"] = "Q1 Reset"
        insights["market_conditions"] = "Lower CPMs, post-holiday fatigue, New Year motivation"
        insights["recommended_strategies"] = [
            "Capitalize on low CPMs for customer acquisition",
            "Promote self-care and New Year resolutions",
            "Test new creative and audience segments",
            "Build brand awareness before Spring season"
        ]
        insights["cpm_trends"] = "30-50% below holiday peak"
        insights["competition_level"] = "Low to Medium"
    
    # Valentine's Day (February)
    elif 9 <= week_int <= 11:
        insights["season"] = "Valentine's Season"
        insights["market_conditions"] = "Moderate CPMs, gift-focused consumer behavior"
        insights["recommended_strategies"] = [
            "Promote romantic and self-love themed designs",
            "Target both gift-givers and self-purchasers",
            "Emphasize fast shipping and gift packaging"
        ]
        insights["cpm_trends"] = "15-25% above baseline"
        insights["competition_level"] = "Medium"
    
    # Spring/Easter (March - April)
    elif 12 <= week_int <= 17:
        insights["season"] = "Spring/Easter"
        insights["market_conditions"] = "Rising CPMs, fresh start mentality, pastel trends"
        insights["recommended_strategies"] = [
            "Feature bright and pastel color palettes",
            "Emphasize renewal and fresh looks",
            "Target event attendance (weddings, Easter gatherings)"
        ]
        insights["cpm_trends"] = "10-20% above baseline"
        insights["competition_level"] = "Medium"
    
    # Mother's Day (May)
    elif 18 <= week_int <= 21:
        insights["season"] = "Mother's Day"
        insights["market_conditions"] = "High gift intent, premium products perform well"
        insights["recommended_strategies"] = [
            "Promote premium gift sets and bundles",
            "Target daughters/sons looking for gifts",
            "Emphasize pampering and self-care"
        ]
        insights["cpm_trends"] = "20-30% above baseline"
        insights["competition_level"] = "Medium to High"
    
    # Summer (June - August)
    elif 22 <= week_int <= 35:
        insights["season"] = "Summer"
        insights["market_conditions"] = "Moderate CPMs, vacation/travel themes"
        insights["recommended_strategies"] = [
            "Feature bright, bold summer colors",
            "Promote travel-friendly nail kits",
            "Target vacation and event preparation",
            "Lower budgets during late July/early August vacation weeks"
        ]
        insights["cpm_trends"] = "5-15% above baseline"
        insights["competition_level"] = "Medium"
    
    # Back-to-School (August - September)
    elif 36 <= week_int <= 39:
        insights["season"] = "Back-to-School"
        insights["market_conditions"] = "Rising CPMs, routine-building consumer behavior"
        insights["recommended_strategies"] = [
            "Target busy moms and teachers",
            "Promote quick-apply solutions",
            "Emphasize professional and understated designs"
        ]
        insights["cpm_trends"] = "10-20% above baseline"
        insights["competition_level"] = "Medium"
    
    # Q4 Preparation (October - early November)
    elif 40 <= week_int <= 44:
        insights["season"] = "Q4 Ramp-Up"
        insights["market_conditions"] = "Steadily increasing CPMs, holiday prep begins"
        insights["recommended_strategies"] = [
            "Begin holiday creative testing",
            "Build lookalike audiences for holiday season",
            "Gradually increase budgets week-over-week",
            "Start early brand awareness for Black Friday/Christmas"
        ]
        insights["cpm_trends"] = "15-30% above baseline and rising"
        insights["competition_level"] = "Medium to High"
    
    # Pre-Holiday (mid to late November)
    else:  # 45-47
        insights["season"] = "Pre-Holiday Sprint"
        insights["market_conditions"] = "Rapidly rising CPMs, high consumer intent"
        insights["recommended_strategies"] = [
            "Finalize holiday creative and offers",
            "Increase budgets significantly (30-50%)",
            "Focus on conversion campaigns",
            "Ensure inventory messaging is clear"
        ]
        insights["cpm_trends"] = "50-100% above baseline"
        insights["competition_level"] = "High"
    
    return insights


def calculate_campaign_type_splits(
    total_budget: float,
    campaign_timing: Dict,
    seasonal_insights: Dict
) -> Dict:
    """
    Calculate recommended budget splits across campaign types based on
    timing recommendations and seasonal insights.
    """
    splits = {
        "brand_awareness": 0.25,  # Default 25%
        "sales_performance": 0.50,  # Default 50%
        "retargeting": 0.25,  # Default 25%
    }
    
    # Adjust based on active campaign phases
    active_phases = 0
    if campaign_timing["brand_awareness"]:
        active_phases += 1
    if campaign_timing["sales_performance"]:
        active_phases += 1
    if campaign_timing["retargeting"]:
        active_phases += 1
    
    if active_phases > 0:
        # If multiple phases active, weight towards performance
        if campaign_timing["brand_awareness"]:
            splits["brand_awareness"] = 0.40 if active_phases == 1 else 0.30
        else:
            splits["brand_awareness"] = 0.15
        
        if campaign_timing["sales_performance"]:
            splits["sales_performance"] = 0.50 if active_phases == 1 else 0.45
        else:
            splits["sales_performance"] = 0.35
        
        if campaign_timing["retargeting"]:
            splits["retargeting"] = 0.20 if active_phases == 1 else 0.25
        else:
            splits["retargeting"] = 0.10
    
    # Adjust based on season
    season = seasonal_insights["season"]
    if "Holiday" in season or "Pre-Holiday" in season:
        # Holiday: more retargeting, less awareness
        splits["brand_awareness"] = 0.20
        splits["sales_performance"] = 0.50
        splits["retargeting"] = 0.30
    elif "Q1" in season:
        # Q1: focus on awareness and acquisition
        splits["brand_awareness"] = 0.40
        splits["sales_performance"] = 0.40
        splits["retargeting"] = 0.20
    
    # Normalize to ensure sum = 1.0
    total = sum(splits.values())
    splits = {k: v / total for k, v in splits.items()}
    
    # Calculate dollar amounts
    budget_allocation = {
        f"{k}_dollars": round(total_budget * v, 2)
        for k, v in splits.items()
    }
    budget_allocation.update({
        f"{k}_percent": round(v * 100, 1)
        for k, v in splits.items()
    })
    
    return budget_allocation


def generate_marketing_insights(week: str, campaigns: List[Dict]) -> Dict:
    """
    Main function to generate comprehensive marketing insights for a given week.
    """
    # Get upcoming holidays (next 12 weeks)
    year, week_num = week.split("-W")
    year_int = int(year)
    week_int = int(week_num)
    current_date = datetime.fromisocalendar(year_int, week_int, 1)
    
    # Filter holidays within next 12 weeks
    upcoming_holidays = []
    for holiday in HOLIDAY_CALENDAR:
        holiday_date = datetime(year_int, holiday["month"], holiday["day"])
        if holiday_date < current_date:
            # Try next year
            holiday_date = datetime(year_int + 1, holiday["month"], holiday["day"])
        
        weeks_until = (holiday_date - current_date).days // 7
        if 0 <= weeks_until <= 12:
            upcoming_holidays.append({**holiday, "weeks_until": weeks_until})
    
    # Get recommendations
    timing_recs = get_campaign_timing_recommendations(week, upcoming_holidays)
    seasonal = get_seasonal_insights(week)
    
    # Calculate total budget from campaigns
    total_budget = sum(c.get("recommendedSpend", c.get("spend", 0)) for c in campaigns)
    budget_splits = calculate_campaign_type_splits(total_budget, timing_recs, seasonal)
    
    return {
        "week": week,
        "timing_recommendations": timing_recs,
        "seasonal_insights": seasonal,
        "budget_allocation": budget_splits,
        "upcoming_holidays": upcoming_holidays,
    }


HOLIDAY_CALENDAR = [
    {
        "month": 1,
        "day": 1,
        "name": "New Year's Day",
        "impact": "New Year sales and resolutions drive self-care purchases",
        "preparation_weeks": 6,
    },
    {
        "month": 2,
        "day": 14,
        "name": "Valentine's Day",
        "impact": "Giftable nail bundles and romantic themes trend upward",
        "preparation_weeks": 6,
    },
    {
        "month": 3,
        "day": 20,
        "name": "Spring Equinox",
        "impact": "Fresh start mentality, pastel and bright color trends",
        "preparation_weeks": 4,
    },
    {
        "month": 4,
        "day": 15,
        "name": "Easter (varies)",
        "impact": "Event-focused purchases, family gathering preparations",
        "preparation_weeks": 4,
    },
    {
        "month": 5,
        "day": 12,
        "name": "Mother's Day",
        "impact": "Peak gifting opportunity, premium products perform well",
        "preparation_weeks": 6,
    },
    {
        "month": 6,
        "day": 15,
        "name": "Summer Season Start",
        "impact": "Bright colors, vacation and travel themes",
        "preparation_weeks": 3,
    },
    {
        "month": 7,
        "day": 4,
        "name": "Independence Day",
        "impact": "Patriotic themes, event preparations",
        "preparation_weeks": 3,
    },
    {
        "month": 9,
        "day": 1,
        "name": "Back-to-School",
        "impact": "Routine-building, professional designs, teacher targeting",
        "preparation_weeks": 4,
    },
    {
        "month": 10,
        "day": 31,
        "name": "Halloween",
        "impact": "Themed designs, party preparation",
        "preparation_weeks": 4,
    },
    {
        "month": 11,
        "day": 28,
        "name": "Thanksgiving",
        "impact": "Family gathering prep, gratitude themes",
        "preparation_weeks": 6,
    },
    {
        "month": 11,
        "day": 29,
        "name": "Black Friday",
        "impact": "Peak shopping event, extreme competition, highest ROAS potential",
        "preparation_weeks": 8,
    },
    {
        "month": 12,
        "day": 2,
        "name": "Cyber Monday",
        "impact": "Online shopping peak, last-minute deals",
        "preparation_weeks": 8,
    },
    {
        "month": 12,
        "day": 25,
        "name": "Christmas",
        "impact": "Peak gifting season, premium products, limited editions",
        "preparation_weeks": 8,
    },
]
