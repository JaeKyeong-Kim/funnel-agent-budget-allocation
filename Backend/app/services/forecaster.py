"""
Forecaster Service - Historical Pattern-based Future Week Prediction
October 데이터로 November 예산을 제안하는 예측 시스템
"""

from __future__ import annotations

import copy
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import numpy as np


def _week_to_datetime(week: str) -> datetime:
    """Convert 'YYYY-WWW' to datetime"""
    year, week_num = week.split('-W')
    return datetime.fromisocalendar(int(year), int(week_num), 1)


def _get_week_datetime(week: str) -> datetime:
    """Get datetime for the given week (Wednesday noon)"""
    try:
        year, week_num = week.split('-W')
        year_int = int(year)
        week_int = int(week_num)
        jan4 = datetime(year_int, 1, 4)
        week_start = jan4 + timedelta(days=-jan4.weekday(), weeks=week_int-1)
        return week_start + timedelta(days=2, hours=12)
    except:
        return datetime(2025, 1, 1, 12, 0, 0)


def _add_weeks(week: str, weeks_delta: int) -> str:
    """Add N weeks to a week string"""
    dt = _week_to_datetime(week)
    new_dt = dt + timedelta(weeks=weeks_delta)
    iso_year, iso_week, _ = new_dt.isocalendar()
    return f"{iso_year}-W{iso_week:02d}"


def forecast_future_week(
    historical_weeks: Dict[str, List[Dict]],
    target_week: str,
    lookback_weeks: int = 4
) -> Tuple[List[Dict], Dict]:
    """
    과거 데이터 패턴을 학습하여 미래 주간 예측
    
    Args:
        historical_weeks: {week: [campaigns]} 과거 데이터
        target_week: 예측할 미래 주간 (e.g., "2024-W48")
        lookback_weeks: 참고할 과거 주간 수 (기본 4주)
    
    Returns:
        (forecasted_campaigns, forecast_metadata)
    """
    
    # 1. 과거 주간 선택 (target_week 이전의 N주)
    available_weeks = sorted(historical_weeks.keys())
    
    if not available_weeks:
        raise ValueError("No historical data available for forecasting")
    
    # Target week가 미래인지 확인
    last_available_week = available_weeks[-1]
    target_dt = _week_to_datetime(target_week)
    last_dt = _week_to_datetime(last_available_week)
    
    if target_dt <= last_dt:
        raise ValueError(
            f"Target week {target_week} must be in the future. "
            f"Latest available: {last_available_week}"
        )
    
    # 2. Lookback 주간 선택
    lookback_week_list = available_weeks[-lookback_weeks:]
    
    # 3. 캠페인별 트렌드 분석
    campaign_trends = _analyze_campaign_trends(
        historical_weeks, lookback_week_list
    )
    
    # 4. 계절성/휴일 패턴 반영
    seasonal_factor = _calculate_seasonal_factor(target_week, last_available_week)
    
    # 5. 미래 주간 예측 생성
    forecasted_campaigns = []
    
    # 최근 주간을 base로 사용
    base_week = lookback_week_list[-1]
    base_week_data = historical_weeks[base_week]
    base_campaigns = base_week_data.get("campaigns", []) if isinstance(base_week_data, dict) else base_week_data
    
    for campaign in base_campaigns:
        campaign_key = _get_campaign_key(campaign)
        trend = campaign_trends.get(campaign_key, {})
        
        # Trend 기반 예측
        roi_trend = trend.get("roi_growth", 0.0)
        spend_trend = trend.get("spend_growth", 0.0)
        
        # 계절성 반영
        roi_forecast = campaign["roi"] * (1 + roi_trend) * seasonal_factor
        spend_forecast = campaign["spend"] * (1 + spend_trend) * seasonal_factor
        
        # 예측 신뢰도 계산
        confidence = _calculate_forecast_confidence(trend, lookback_weeks)
        
        forecasted_campaign = copy.deepcopy(campaign)
        forecasted_campaign.update({
            "id": f"{target_week}-{campaign_key}",
            "week": target_week,
            "roi": round(roi_forecast, 2),
            "spend": round(spend_forecast, 2),
            "predictedROI": round(roi_forecast, 2),
            "forecastConfidence": round(confidence, 3),
            "forecastMethod": "historical_trend",
            "basedOnWeeks": lookback_week_list,
            "trendGrowth": round(roi_trend * 100, 2),  # %
            "seasonalFactor": round(seasonal_factor, 3),
            "status": "forecasted",
        })
        
        # 예상 metrics 재계산
        forecasted_campaign["conversionValue"] = round(
            spend_forecast * (1 + roi_forecast), 2
        )
        forecasted_campaign["roas"] = round(
            forecasted_campaign["conversionValue"] / max(spend_forecast, 1), 2
        )
        
        forecasted_campaigns.append(forecasted_campaign)
    
    # 6. Forecast Metadata
    forecast_metadata = {
        "targetWeek": target_week,
        "basedOnWeeks": lookback_week_list,
        "lookbackPeriod": lookback_weeks,
        "forecastMethod": "historical_trend_analysis",
        "seasonalFactor": round(seasonal_factor, 3),
        "avgConfidence": round(
            np.mean([c["forecastConfidence"] for c in forecasted_campaigns]), 3
        ),
        "totalCampaigns": len(forecasted_campaigns),
        "forecastedAt": _get_week_datetime(target_week).isoformat(),
    }
    
    return forecasted_campaigns, forecast_metadata


def _get_campaign_key(campaign: Dict) -> str:
    """캠페인 고유 키 생성"""
    return f"{campaign['campaign']}-{campaign['segment']}-{campaign['channel']}-{campaign['region']}"


def _analyze_campaign_trends(
    historical_weeks: Dict[str, Dict],
    week_list: List[str]
) -> Dict[str, Dict]:
    """
    각 캠페인의 트렌드 분석 (ROI, Spend 증감률)
    """
    campaign_history = {}
    
    # 주간별 데이터 수집
    for week in week_list:
        week_data = historical_weeks[week]
        campaigns = week_data.get("campaigns", []) if isinstance(week_data, dict) else week_data
        
        for campaign in campaigns:
            key = _get_campaign_key(campaign)
            
            if key not in campaign_history:
                campaign_history[key] = {
                    "roi_values": [],
                    "spend_values": [],
                    "weeks": []
                }
            
            campaign_history[key]["roi_values"].append(campaign["roi"])
            campaign_history[key]["spend_values"].append(campaign["spend"])
            campaign_history[key]["weeks"].append(week)
    
    # 트렌드 계산 (선형 회귀)
    trends = {}
    
    for key, history in campaign_history.items():
        if len(history["roi_values"]) < 2:
            trends[key] = {
                "roi_growth": 0.0,
                "spend_growth": 0.0,
                "data_points": len(history["roi_values"])
            }
            continue
        
        # ROI 트렌드 (간단한 평균 증감률)
        roi_values = history["roi_values"]
        roi_growth = (roi_values[-1] - roi_values[0]) / max(roi_values[0], 0.01)
        
        # Spend 트렌드
        spend_values = history["spend_values"]
        spend_growth = (spend_values[-1] - spend_values[0]) / max(spend_values[0], 1)
        
        # 변동성 계산 (표준편차)
        roi_volatility = np.std(roi_values) / max(np.mean(roi_values), 0.01)
        
        trends[key] = {
            "roi_growth": roi_growth,
            "spend_growth": spend_growth,
            "roi_volatility": roi_volatility,
            "data_points": len(roi_values),
            "last_roi": roi_values[-1],
            "last_spend": spend_values[-1],
        }
    
    return trends


def _calculate_seasonal_factor(target_week: str, base_week: str) -> float:
    """
    계절성 팩터 계산 (휴일 시즌 고려)
    """
    target_dt = _week_to_datetime(target_week)
    _, target_week_num = target_week.split('-W')
    week_num = int(target_week_num)
    
    # 휴일 시즌 (11월-12월) 부스트
    if week_num >= 44:  # November-December
        return 1.25  # 25% 증가 예상
    
    # Back-to-school (8월-9월)
    if 35 <= week_num <= 37:
        return 1.10
    
    # Summer sale (6월)
    if 22 <= week_num <= 26:
        return 1.08
    
    # Valentine's Day (2월)
    if 5 <= week_num <= 7:
        return 1.12
    
    # 일반 시즌
    return 1.00


def _calculate_forecast_confidence(trend: Dict, lookback_weeks: int) -> float:
    """
    예측 신뢰도 계산 (0-1)
    
    Factors:
    - 데이터 포인트 수 (많을수록 높음)
    - ROI 변동성 (낮을수록 높음)
    - 트렌드 일관성
    """
    data_points = trend.get("data_points", 0)
    volatility = trend.get("roi_volatility", 1.0)
    
    # Data points 점수 (최대 0.5)
    data_score = min(data_points / lookback_weeks, 1.0) * 0.5
    
    # Volatility 점수 (최대 0.3)
    volatility_score = max(0, (1 - volatility)) * 0.3
    
    # Base confidence (최대 0.2)
    base_confidence = 0.2
    
    total_confidence = data_score + volatility_score + base_confidence
    
    return min(total_confidence, 0.95)  # 최대 95%


def generate_forecast_summary(
    forecasted_campaigns: List[Dict],
    forecast_metadata: Dict
) -> Dict:
    """
    예측 결과 요약 생성
    """
    if not forecasted_campaigns:
        return {
            "totalForecasted Spend": 0,
            "avgForecastedROI": 0,
            "campaignCount": 0
        }
    
    total_spend = sum(c["spend"] for c in forecasted_campaigns)
    weighted_roi = sum(
        c["roi"] * c["spend"] for c in forecasted_campaigns
    ) / max(total_spend, 1)
    
    return {
        "totalForecastedSpend": round(total_spend, 2),
        "avgForecastedROI": round(weighted_roi, 2),
        "avgForecastedROAS": round(
            sum(c.get("roas", 0) for c in forecasted_campaigns) / len(forecasted_campaigns), 2
        ),
        "campaignCount": len(forecasted_campaigns),
        "avgConfidence": forecast_metadata["avgConfidence"],
        "seasonalFactor": forecast_metadata["seasonalFactor"],
        "forecastMethod": forecast_metadata["forecastMethod"],
    }
