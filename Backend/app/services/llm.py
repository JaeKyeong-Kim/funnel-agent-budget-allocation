from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Dict, List

from openai import OpenAI

from app.config import settings
from app.services.trend_feed import get_trends_for_week
from app.services.marketing_intelligence import generate_marketing_insights


def _get_week_datetime(week: str) -> datetime:
  """
  Get a datetime for the given week, returning mid-week to match data timeframe.
  """
  try:
    year, week_num = week.split('-W')
    year_int = int(year)
    week_int = int(week_num)
    jan4 = datetime(year_int, 1, 4)
    week_start = jan4 + timedelta(days=-jan4.weekday(), weeks=week_int-1)
    return week_start + timedelta(days=2, hours=12)  # Wednesday noon
  except:
    return datetime(2025, 1, 1, 12, 0, 0)


def _fetch_real_time_trends(week: str, campaigns: List[Dict]) -> List[Dict]:
  """
  Fetch real-time trends and news relevant to marketing campaigns.
  Now uses the trend_feed system for accurate time-based data.
  """
  # Use the trend feed system for accurate week-specific trends
  return get_trends_for_week(week)


def _fmt_percent(value: float) -> str:
  return f"{value:.1f}%"


def _compose_forward_look(holiday_context: Dict | None, scenario_inputs: List[Dict] | None) -> str:
  parts: List[str] = []
  if holiday_context:
    if holiday_context["daysAway"] > 0:
      timing = f"in {holiday_context['daysAway']} days"
    elif holiday_context["daysAway"] == 0:
      timing = "this week"
    else:
      timing = f"{abs(holiday_context['daysAway'])} days ago (still influencing demand)"
    parts.append(
      f"{holiday_context['name']} hits {timing}; {holiday_context['impact']}. Prioritize creatives that lean into the holiday intent signal."
    )
  if scenario_inputs:
    user_notes = [note for note in scenario_inputs if note.get("source") == "user"]
    anchor = user_notes[-1]["text"] if user_notes else scenario_inputs[-1]["text"]
    parts.append(anchor)
  if not parts:
    return "No major seasonal triggers detected; maintain balanced spend with incremental tests on top ROAS channels."
  return " ".join(parts)


def _build_analysis_prompt(
  week: str,
  campaigns: List[Dict],
  summary: Dict,
  historical_context: Dict | None = None,
  holiday_context: Dict | None = None,
  scenario_inputs: List[Dict] | None = None,
  real_time_trends: List[Dict] | None = None,
) -> str:
  """Build analysis prompt for EDMOND (Expert Decision Model for Optimization and Narrative Discovery)."""
  
  # Campaign data summary
  campaign_summary = []
  for c in campaigns[:10]:  # Top 10 only
    campaign_summary.append(
      f"- {c['campaign']} ({c['channel']}, {c['segment']}): "
      f"Spend ${c['spend']:.2f}, ROI {c.get('roi', 0):.2f}x, "
      f"CTR {c.get('ctr', 0):.2f}%, CVR {c.get('cvr', 0):.2f}%"
    )
  
  campaigns_text = "\n".join(campaign_summary)
  
  # Historical context
  historical_text = ""
  if historical_context:
    historical_text = f"""
Week-over-Week Trends:
- WoW Change: {historical_context.get('weekOverWeekChange', 0):.1f}%
- Seasonal Pattern: {historical_context.get('seasonalPattern', 'N/A')}
"""
  
  holiday_text = (
    f"- Upcoming Holiday: {holiday_context['name']} on {holiday_context['date']} ({holiday_context['daysAway']} day lead)\n"
    f"- Expected Impact: {holiday_context['impact']}"
    if holiday_context
    else "- No major US holiday within the next 3 weeks"
  )

  scenario_text = "- No analyst or news context submitted"
  if scenario_inputs:
    scenario_lines = []
    for note in scenario_inputs[-5:]:
      scenario_lines.append(f"- [{note.get('category', 'custom').title()}] {note.get('text')}")
    scenario_text = "\n".join(scenario_lines)
  
  # Real-time trends and news
  trends_text = "- No real-time trends available"
  if real_time_trends:
    trends_lines = []
    for trend in real_time_trends[:5]:
      trends_lines.append(
        f"- [{trend.get('type', 'trend').title()}] {trend.get('title')}: "
        f"{trend.get('description')} (Source: {trend.get('source')}, Relevance: {trend.get('relevance', 0)*100:.0f}%)"
      )
    trends_text = "\n".join(trends_lines)
  
  # Marketing intelligence insights
  marketing_insights = generate_marketing_insights(week, campaigns)
  timing_recs = marketing_insights.get("timing_recommendations", {})
  seasonal_info = marketing_insights.get("seasonal_insights", {})
  upcoming_holidays = marketing_insights.get("upcoming_holidays", [])
  
  # Format campaign timing recommendations
  timing_text = ""
  if timing_recs.get("rationale"):
    timing_text = "### Campaign Timing Recommendations\n"
    for rationale in timing_recs["rationale"][:3]:
      timing_text += f"- {rationale}\n"
  
  # Format seasonal insights
  seasonal_text = ""
  if seasonal_info:
    seasonal_text = f"""### Seasonal Market Conditions
- Season: {seasonal_info.get('season', 'N/A')}
- Market Conditions: {seasonal_info.get('market_conditions', 'N/A')}
- CPM Trends: {seasonal_info.get('cpm_trends', 'N/A')}
- Competition Level: {seasonal_info.get('competition_level', 'N/A')}
"""
    if seasonal_info.get('recommended_strategies'):
      seasonal_text += "Recommended Strategies:\n"
      for strategy in seasonal_info['recommended_strategies'][:3]:
        seasonal_text += f"  - {strategy}\n"
  
  # Format upcoming holidays
  holidays_text = ""
  if upcoming_holidays:
    holidays_text = "### Upcoming Events (Next 12 Weeks)\n"
    for holiday in upcoming_holidays[:5]:
      weeks_until = holiday.get('weeks_until', 0)
      holidays_text += f"- {holiday['name']} in {weeks_until} weeks: {holiday.get('impact', 'N/A')}\n"

  prompt = f"""You are EDMOND (Expert Decision Model for Optimization and Narrative Discovery), a specialized marketing budget optimization AI. Analyze the following campaign performance data and provide actionable insights in English.

## Week {week} Analysis

### Overall Summary
- Total Budget: ${summary.get('totalSpend', 0):,.2f}
- Total Conversions: {summary.get('totalConversions', 0):,.0f}
- Total Conversion Value: ${summary.get('totalConversionValue', 0):,.2f}
- Average ROI: {summary.get('avgROI', 0):.2f}x
- Average ROAS: {summary.get('avgROAS', 0):.2f}x

### Key Campaigns (Top 10 by Performance)
{campaigns_text}
{historical_text}

### Holiday & Seasonal Context
{holiday_text}

### Real-Time Market Trends & News
{trends_text}

{timing_text}

{seasonal_text}

{holidays_text}

### Campaign Timeline Guidelines
- Brand Awareness Campaigns: Optimal planning window is 6-8 weeks ahead
- Sales Conversion Campaigns: Optimize 2-4 weeks in advance
- Retargeting Campaigns: Most effective with 1-2 week turnaround
- Consider where current campaigns are in their lifecycle when recommending budget shifts

### Scenario & News Inputs
{scenario_text}

Respond with a JSON object in this exact format:
{{
  "summary": "2-3 sentence executive summary of overall campaign performance and key trends",
  "topPerformers": [
    {{
      "campaign": "campaign name",
      "reason": "why this campaign is performing well",
      "recommendation": "actionable recommendation"
    }}
  ],
  "riskySegments": [
    {{
      "campaign": "campaign name",
      "risk": "high or medium",
      "reason": "risk factors identified",
      "mitigation": "specific mitigation strategy"
    }}
  ],
  "budgetRecommendations": [
    {{
      "fromCampaign": "campaign to reduce budget from",
      "toCampaign": "campaign to increase budget to",
      "amount": 100.5,
      "expectedROIGain": 0.8,
      "reasoning": "rationale for reallocation",
      "referencedTrends": ["trend title or holiday name that influenced this recommendation"]
    }}
  ],
  "anomalies": ["anomaly 1", "anomaly 2"],
  "keyInsights": ["strategic insight 1", "strategic insight 2"],
  "forwardLook": "2 sentence future-facing summary that ties projections to holiday/season/news context",
  "evidenceSources": [
    {{
      "type": "trend",
      "description": "specific trend observation with data",
      "confidence": "high or medium or low",
      "source": "historical_data or scenario_input or seasonal_pattern or real_time_news",
      "linkedInsight": "which keyInsight or recommendation this supports"
    }}
  ]
}}

**Critical Rules**:
1. Return ONLY valid JSON
2. ALL text fields must be in professional English with marketing domain terminology
3. amount and expectedROIGain MUST be numeric values only (no units or symbols)
4. expectedROIGain should be decimal format (e.g., 0.5, 1.2, 2.0)
5. Use professional marketing terms: ROAS, ROI, CTR, CVR, conversion funnel, customer segments, channel mix, etc.
6. Tie the forwardLook commentary directly to the holiday + scenario inputs so budget owners understand the future rationale.
7. Include 3-5 evidenceSources that support your key insights and recommendations with specific data points
8. Each evidenceSource should reference actual campaign metrics, historical patterns, scenario inputs, OR real-time trends
9. Use linkedInsight to connect evidence back to specific recommendations or insights
10. In budgetRecommendations, include referencedTrends array to show which real-time trends/holidays influenced each decision"""
  
  return prompt


def _fallback_analysis(
  week: str,
  campaigns: List[Dict],
  summary: Dict,
  holiday_context: Dict | None = None,
  scenario_inputs: List[Dict] | None = None,
  real_time_trends: List[Dict] | None = None,
) -> Dict:
  """Fallback analysis when OpenAI API is unavailable"""
  total_spend = summary.get("totalSpend", 1) or 1
  
  # Top performers
  top = sorted(campaigns, key=lambda c: c.get("roi", 0) or 0, reverse=True)[:3]
  top_performers = []
  for c in top:
    roi = c.get("roi", 0)
    top_performers.append({
      "campaign": c["campaign"],
      "reason": f"Strong ROI of {roi:.2f}x with high conversion efficiency",
      "recommendation": "Consider increasing budget by 15-20% to capitalize on performance"
    })
  
  # Risky segments
  bottom = sorted(campaigns, key=lambda c: c.get("roi", 0) or 0)[:3]
  risky = []
  for c in bottom:
    roi = c.get("roi", 0)
    risky.append({
      "campaign": c["campaign"],
      "risk": "high" if roi < 1.2 else "medium",
      "reason": f"Low ROI of {roi:.2f}x indicates underperformance",
      "mitigation": "Refresh creative assets and retarget audience segments"
    })
  
  summary_text = (
    f"Week {week} generated ${summary.get('totalConversionValue', 0):,.0f} in conversion value "
    f"from ${summary.get('totalSpend', 0):,.0f} in total spend "
    f"(average ROI {summary.get('avgROI', 0):.2f}x)."
  )
  if holiday_context:
    summary_text += f" {holiday_context['name']} ({holiday_context['date']}) is {holiday_context['daysAway']} days away, so gift-ready creatives should stay funded."
  
  return {
    "summary": summary_text,
    "topPerformers": top_performers,
    "riskySegments": risky,
    "budgetRecommendations": [],
    "anomalies": ["Using fallback analysis - OpenAI API unavailable"],
    "keyInsights": [
      f"Operating {len(campaigns)} active campaigns",
      f"Portfolio average ROI: {summary.get('avgROI', 0):.2f}x",
    ],
    "evidenceSources": [
      {
        "type": "trend",
        "description": f"Portfolio contains {len(campaigns)} active campaigns across multiple channels",
        "confidence": "high",
        "source": "historical_data",
        "linkedInsight": "Portfolio management"
      }
    ],
    "referencedTrends": real_time_trends or [],
    "generatedAt": _get_week_datetime(week).isoformat(),
    "forwardLook": _compose_forward_look(holiday_context, scenario_inputs),
  }


def generate_llm_analysis(
  week: str,
  campaigns: List[Dict],
  summary: Dict,
  historical_context: Dict | None = None,
  holiday_context: Dict | None = None,
  scenario_inputs: List[Dict] | None = None,
  constraints: Dict | None = None,
) -> Dict:
  """
  Generate marketing analysis using EDMOND Agent.

  기존 단일 LLM 호출 → OpenAI Function Calling 기반 ReAct Agent로 전환.
  Agent가 스스로 Tool(ML예측, 최적화, 트렌드, 이상탐지 등)을 선택·실행합니다.
  """
  from app.services.agent import run_agent

  # 제약조건 기본값
  if constraints is None:
    total_spend = summary.get("totalSpend", 0)
    campaign_count = len(campaigns)
    min_spend = max(750, total_spend * 0.02 / max(campaign_count, 1))
    constraints = {
      "minSpendPerCampaign": round(min_spend, 2),
      "maxTotalBudget": round(total_spend * 1.15, 2),
      "segmentLocks": [],
      "geoRequirements": [],
      "ctrThreshold": 0.5,
      "channelLimits": [],
    }

  try:
    analysis = run_agent(
      week=week,
      campaigns=campaigns,
      summary=summary,
      constraints=constraints,
      historical_context=historical_context,
      holiday_context=holiday_context,
      scenario_inputs=scenario_inputs,
    )
    print(f"✅ EDMOND Agent analysis complete for {week} "
          f"(tools: {analysis.get('agentMeta', {}).get('toolsUsed', [])})")
    return analysis

  except Exception as e:
    print(f"❌ EDMOND Agent error: {e} — falling back to offline mode")
    real_time_trends = _fetch_real_time_trends(week, campaigns)
    return _fallback_analysis(week, campaigns, summary, holiday_context, scenario_inputs, real_time_trends)
