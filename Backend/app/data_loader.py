from __future__ import annotations

import copy
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple
from uuid import uuid4

import pandas as pd

from app.config import settings
from app.schemas import (
  ApprovalResponse,
  ApproveRequest,
  ConstraintPayload,
  FlowStatus,
  HistoryEntry,
  LLMAnalysis,
  OptimizationResult,
  OptimizeRequest,
  ScenarioInsightRequest,
  SummaryMetrics,
  WeekSnapshot,
  WeekSummary,
  WeeksResponse,
)
from app.services import history as history_service
from app.services import forecaster, llm, ml, optimizer
from app.services.trend_feed import compute_trend_signal


def _get_week_datetime(week: str) -> datetime:
  """
  Get a datetime object for the given week string (e.g., '2025-W04').
  Returns the middle of the week (Wednesday) to represent that week's timeframe.
  This ensures timestamps match the data's time period instead of using system time.
  """
  try:
    year, week_num = week.split('-W')
    year_int = int(year)
    week_int = int(week_num)
    # Get the Monday of the ISO week
    jan4 = datetime(year_int, 1, 4)
    week_start = jan4 + timedelta(days=-jan4.weekday(), weeks=week_int-1)
    # Return Wednesday (middle of week) at noon
    return week_start + timedelta(days=2, hours=12)
  except:
    # Fallback to a default date in 2025 if parsing fails
    return datetime(2025, 1, 1, 12, 0, 0)


def _slugify(value: str) -> str:
  return (
    value.lower()
    .replace(" ", "-")
    .replace("/", "-")
    .replace("%", "")
    .replace("+", "plus")
  )


def _derive_channel(source_medium: str | float | None) -> str:
  if not isinstance(source_medium, str):
    return "Direct"
  lowered = source_medium.lower()
  if "facebook" in lowered or "m.facebook" in lowered or "l.facebook" in lowered:
    return "Meta"
  if "instagram" in lowered:
    return "Instagram"
  if "google / cpc" in lowered or "google / paid" in lowered:
    return "Google Ads"
  if "google / organic" in lowered:
    return "Google Organic"
  if "direct" in lowered or "(direct)" in lowered:
    return "Direct"
  if "email" in lowered:
    return "Email"
  if "bing" in lowered:
    return "Bing"
  if "tiktok" in lowered:
    return "TikTok"
  if "referral" in lowered:
    return "Referral"
  return "Mixed"


def _derive_region(zip_code: str | float | None) -> str:
  if not isinstance(zip_code, str):
    return "Unknown"
  digits = "".join(ch for ch in zip_code if ch.isdigit())
  if len(digits) < 3:
    return "Unknown"
  prefix = int(digits[:3])
  if prefix >= 900:
    return "US-West"
  if prefix >= 700:
    return "US-South"
  if prefix >= 500:
    return "US-Mid"
  return "US-East"


def _week_dates(week: str) -> Tuple[str, str]:
  year, week_number = week.split("-W")
  try:
    start = datetime.fromisocalendar(int(year), int(week_number), 1)
    end = datetime.fromisocalendar(int(year), int(week_number), 7)
  except ValueError:
    # Handle invalid week numbers (e.g., week 53 in years without 53 weeks)
    if int(week_number) == 53:
      # Use week 52 or week 1 of next year
      try:
        start = datetime.fromisocalendar(int(year), 52, 1)
        end = datetime.fromisocalendar(int(year), 52, 7)
      except:
        start = datetime.fromisocalendar(int(year) + 1, 1, 1)
        end = datetime.fromisocalendar(int(year) + 1, 1, 7)
    else:
      # Default to Jan 1 of the year
      start = datetime(int(year), 1, 1)
      end = datetime(int(year), 1, 7)
  return start.date().isoformat(), end.date().isoformat()


def _get_next_week(week: str) -> str:
  """Calculate the next week in ISO format (YYYY-Www)"""
  year, week_number = week.split("-W")
  year_int = int(year)
  week_int = int(week_number)
  
  # Get the date of the current week
  try:
    current_date = datetime.fromisocalendar(year_int, week_int, 1)
  except ValueError:
    # Handle week 53 edge case
    current_date = datetime(year_int, 12, 28)
  
  # Add 7 days to get next week
  next_date = current_date + timedelta(days=7)
  
  # Get ISO week number
  iso_calendar = next_date.isocalendar()
  return f"{iso_calendar[0]}-W{str(iso_calendar[1]).zfill(2)}"


def _seasonal_pattern(week: str) -> str:
  _, week_number = week.split("-W")
  wn = int(week_number)
  if wn >= 48 or wn <= 2:
    return "Holiday Peak"
  if 35 <= wn <= 37:
    return "Back-to-school"
  if 22 <= wn <= 26:
    return "Summer Sale"
  return "Regular Season"


def _default_constraints(total_spend: float, campaign_count: int) -> Dict:
  min_spend = max(750, total_spend * 0.02 / max(campaign_count, 1))
  return {
    "minSpendPerCampaign": round(min_spend, 2),
    "maxTotalBudget": round(total_spend * 1.15, 2),
    "segmentLocks": [],
    "geoRequirements": [],
    "ctrThreshold": 0.5,
    "channelLimits": [],
  }


HOLIDAY_TEMPLATES = [
  {
    "month": 2,
    "day": 14,
    "name": "Valentine's Day",
    "impact": "Giftable nail bundles and heart-themed art trend upward ~2 weeks prior",
  },
  {
    "month": 5,
    "day": 12,
    "name": "Mother's Day",
    "impact": "Self-care gifting drives higher ROAS for pampering sets",
  },
  {
    "month": 7,
    "day": 4,
    "name": "Independence Day",
    "impact": "Patriotic palettes see higher CTR across paid social",
  },
  {
    "month": 10,
    "day": 31,
    "name": "Halloween",
    "impact": "Themed nail art demand peaks; gothic and orange-black palettes drive CTR",
  },
  {
    "month": 11,
    "day": 28,
    "name": "Thanksgiving Weekend",
    "impact": "Doorbuster nail kits spark sharp CPM inflation across Meta",
  },
  {
    "month": 11,
    "day": 29,
    "name": "Black Friday",
    "impact": "ROAS spikes but competition for impression share requires earlier budgets",
  },
  {
    "month": 12,
    "day": 25,
    "name": "Christmas",
    "impact": "Peak gifting season; glam + limited editions convert 20% faster",
  },
]


def _default_flow_status(week: str) -> Dict:
  timestamp = _get_week_datetime(week).isoformat()
  return {
    "week": week,
    "dataIngestion": "complete",
    "mlPrediction": "complete",
    "llmExplanation": "complete",
    "constraintApplication": "pending",
    "optimization": "pending",
    "humanApproval": "pending",
    "metadata": {
      "dataIngestion": {"endTime": timestamp},
      "mlPrediction": {"endTime": timestamp},
      "llmExplanation": {"endTime": timestamp},
    },
  }


def _holiday_context_for_week(week: str) -> Dict | None:
  year, week_number = week.split("-W")
  
  # Handle edge case: Week 53 doesn't exist in all years
  # ISO 8601: Week 53 only exists if Jan 1 is Thursday or leap year + Jan 1 is Wednesday
  try:
    start = datetime.fromisocalendar(int(year), int(week_number), 1)
    end = datetime.fromisocalendar(int(year), int(week_number), 7)
  except ValueError:
    # If week 53 doesn't exist, use week 52 or week 1 of next year
    if int(week_number) == 53:
      # Try week 52 of same year
      try:
        start = datetime.fromisocalendar(int(year), 52, 1)
        end = datetime.fromisocalendar(int(year), 52, 7)
      except:
        # Use week 1 of next year
        start = datetime.fromisocalendar(int(year) + 1, 1, 1)
        end = datetime.fromisocalendar(int(year) + 1, 1, 7)
    else:
      return None
  
  candidates = []
  for template in HOLIDAY_TEMPLATES:
    holiday_date = datetime(int(year), template["month"], template["day"])
    if start - timedelta(days=5) <= holiday_date <= end + timedelta(days=63):
      candidates.append(
        {
          "name": template["name"],
          "date": holiday_date.date().isoformat(),
          "impact": template["impact"],
          "daysAway": (holiday_date - start).days,
        }
      )
  if not candidates:
    return None
  return sorted(candidates, key=lambda item: abs(item["daysAway"]))[0]


def _seed_scenario_insights(week: str, holiday_context: Dict | None) -> List[Dict]:
  now = _get_week_datetime(week).isoformat()
  insights: List[Dict] = []
  
  # Christmas-specific scenario with enhanced detail
  if holiday_context and holiday_context['name'] == "Christmas":
    insights.append(
      {
        "id": str(uuid4()),
        "text": (
          f"Christmas peak gifting season ({holiday_context['date']}) is {holiday_context['daysAway']} days away. "
          "Express shipping cut-off Dec 18th—boost awareness budget 2 weeks prior. "
          "Glam + limited edition collections convert 20% faster; prioritize high-ROI gift bundles."
        ),
        "category": "holiday",
        "source": "system",
        "createdAt": now,
        "applied": False,
      }
    )
    insights.append(
      {
        "id": str(uuid4()),
        "text": (
          "Beauty press highlights the brand's chrome and press-on nail innovation as holiday must-haves. "
          "Tutorial-led creative + loyalty retargeting shows 8-12% lift in conversions. "
          "Social buzz around DIY nail art trending +35% week-over-week."
        ),
        "category": "news",
        "source": "system",
        "createdAt": now,
        "applied": False,
      }
    )
  elif holiday_context:
    # Other holidays
    insights.append(
      {
        "id": str(uuid4()),
        "text": (
          f"{holiday_context['name']} demand window ({holiday_context['date']}) is {holiday_context['daysAway']} days away. "
          "Shift spend toward high-ROI gift bundles + express shipping creative to capture last-minute shoppers."
        ),
        "category": "holiday",
        "source": "system",
        "createdAt": now,
        "applied": False,
      }
    )
    insights.append(
      {
        "id": str(uuid4()),
        "text": (
          "Brand PR coverage highlights chrome and press-on nail launches in top beauty outlets; "
          "pros expect 8-12% higher conversion when retargeting loyalty audiences with tutorial-led creative."
        ),
        "category": "news",
        "source": "system",
        "createdAt": now,
        "applied": False,
      }
    )
  else:
    # No holiday - default beauty news
    insights.append(
      {
        "id": str(uuid4()),
        "text": (
          "Brand PR coverage highlights chrome and press-on nail launches in top beauty outlets; "
          "pros expect 8-12% higher conversion when retargeting loyalty audiences with tutorial-led creative."
        ),
        "category": "news",
        "source": "system",
        "createdAt": now,
        "applied": False,
      }
    )
  
  return insights


class DataRepository:
  def __init__(self, dataset_path: Path | None = None) -> None:
    settings.validate()
    self.dataset_path = dataset_path or settings.dataset_path
    self.use_weekly_files = settings.use_weekly_files
    self.weekly_dataset_dir = settings.weekly_dataset_dir
    self.week_states: Dict[str, Dict] = {}
    self.week_summaries: Dict[str, Dict] = {}
    self.optimization_counts: Dict[str, int] = {}
    self._load()

  def _load_from_weekly_files(self) -> pd.DataFrame:
    """Load data from weekly CSV files instead of single large file"""
    print("📂 Loading data from weekly files...")
    
    weekly_files = sorted(self.weekly_dataset_dir.glob("*.csv"))
    # Exclude summary file
    weekly_files = [f for f in weekly_files if not f.name.startswith("_")]
    
    if not weekly_files:
      raise FileNotFoundError(f"No weekly files found in {self.weekly_dataset_dir}")
    
    print(f"   Found {len(weekly_files)} weekly files")
    
    # Load all weekly files
    dfs = []
    for week_file in weekly_files:
      week_name = week_file.stem  # e.g., "2024-W01"
      try:
        df_week = pd.read_csv(week_file)
        df_week["week"] = week_name  # Pre-assign week
        dfs.append(df_week)
      except Exception as e:
        print(f"   ⚠️  Failed to load {week_file.name}: {e}")
    
    if not dfs:
      raise ValueError("Failed to load any weekly data files")
    
    df = pd.concat(dfs, ignore_index=True)
    print(f"✅ Loaded {len(df):,} rows from {len(dfs)} weeks")
    
    return df

  def _load(self) -> None:
    # Decide whether to use weekly files or single file
    if self.use_weekly_files and self.weekly_dataset_dir.exists():
      try:
        df = self._load_from_weekly_files()
        # Week is already assigned from filename, just parse date for metadata
        df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
        # Don't filter by order_date when using weekly files - week is from filename
      except Exception as e:
        print(f"⚠️  Failed to load weekly files: {e}")
        print(f"   Falling back to full dataset: {self.dataset_path}")
        df = self._load_from_single_file()
    else:
      df = self._load_from_single_file()
    
    # Continue with existing processing logic
    self._process_dataframe(df)
  
  def _load_from_single_file(self) -> pd.DataFrame:
    """Load data from single CSV file (original method)"""
    print(f"📂 Loading data from single file: {self.dataset_path}")
    df = pd.read_csv(self.dataset_path)
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df = df.dropna(subset=["order_date"])
    df["week"] = (
      df["order_date"].dt.isocalendar().year.astype(str)
      + "-W"
      + df["order_date"].dt.isocalendar().week.astype(str).str.zfill(2)
    )
    print(f"✅ Loaded {len(df):,} rows")
    return df
  
  def _process_dataframe(self, df: pd.DataFrame) -> None:
    """Process loaded dataframe (common logic for both loading methods)"""
  def _process_dataframe(self, df: pd.DataFrame) -> None:
    """Process loaded dataframe (common logic for both loading methods)"""
    df["campaign_name"] = df["Session campaign"].fillna("").replace("", pd.NA)
    df["campaign_name"] = df["campaign_name"].fillna(df["Session source / medium"])
    df["campaign_name"] = df["campaign_name"].fillna("Direct / (none)")
    df["segment"] = df["customer_order_type"].fillna("Unknown")
    df["channel"] = df["Session source / medium"].apply(_derive_channel)
    df["region"] = df["Zip code"].astype(str).apply(_derive_region)

    df["conversion_value"] = (
      df["Purchase revenue"]
      .fillna(df["net_sales"])
      .fillna(df["gross_sales"])
      .fillna(0)
    )
    df["conversions"] = df["Ecommerce purchases"].fillna(1)
    df["clicks_estimate"] = (
      df["conversions"] * 28
      + df["Quantity"].fillna(0) * 3
      + df["Items"].fillna(0) * 2
    )
    df["clicks_estimate"] = df["clicks_estimate"].clip(lower=5)
    df["impressions_estimate"] = df["clicks_estimate"] * 22
    df["spend_estimate"] = (
      df["net_sales"].fillna(df["gross_sales"]).fillna(0) * 0.32
      + df["Discount"].fillna(0)
      + df["Quantity"].fillna(0) * 0.85
    )

    agg_cols = [
      "week",
      "campaign_name",
      "segment",
      "channel",
      "region",
    ]

    grouped = (
      df.groupby(agg_cols, as_index=False)
      .agg(
        {
          "spend_estimate": "sum",
          "impressions_estimate": "sum",
          "clicks_estimate": "sum",
          "conversions": "sum",
          "conversion_value": "sum",
          "order_date": "max",
        }
      )
      .rename(
        columns={
          "spend_estimate": "spend",
          "impressions_estimate": "impressions",
          "clicks_estimate": "clicks",
        }
      )
    )

    available_weeks = sorted(grouped["week"].unique())
    
    # Apply week window filter if set
    if settings.week_window > 0:
      selected_weeks = available_weeks[-settings.week_window :]
      print(f"📊 Using last {settings.week_window} weeks: {selected_weeks[0]} to {selected_weeks[-1]}")
    else:
      selected_weeks = available_weeks
      print(f"📊 Using all {len(selected_weeks)} available weeks: {selected_weeks[0]} to {selected_weeks[-1]}")

    for week in selected_weeks:
      week_df = grouped[grouped["week"] == week]
      campaigns: List[Dict] = []
      total_spend = week_df["spend"].sum()
      total_impressions = int(week_df["impressions"].sum())
      total_clicks = int(week_df["clicks"].sum())
      total_conversions = float(week_df["conversions"].sum())
      total_conversion_value = float(week_df["conversion_value"].sum())

      for _, row in week_df.iterrows():
        spend = float(row["spend"])
        impressions = int(row["impressions"])
        clicks = int(row["clicks"])
        conversions = float(row["conversions"])
        conversion_value = float(row["conversion_value"])
        roi = (
          (conversion_value - spend) / spend if spend > 0 else 0
        )
        roas = conversion_value / spend if spend > 0 else 0
        ctr = (clicks / impressions) * 100 if impressions else 0
        cvr = (conversions / clicks) * 100 if clicks else 0

        if roi > 4:
          rec_change = 20
        elif roi > 3:
          rec_change = 12
        elif roi > 2:
          rec_change = 5
        elif roi < 1:
          rec_change = -20
        elif roi < 1.5:
          rec_change = -10
        else:
          rec_change = 0

        campaign_id = f"{week}-{_slugify(row['campaign_name'])}-{_slugify(row['segment'])}-{_slugify(row['region'])}"
        
        # Handle NaT (Not a Time) for order_date
        last_updated = row["order_date"]
        if pd.isna(last_updated):
          # Use week start date as fallback
          start_date, _ = _week_dates(week)
          last_updated_str = start_date
        else:
          last_updated_str = last_updated.isoformat()
        
        campaigns.append(
          {
            "id": campaign_id,
            "week": week,
            "campaign": row["campaign_name"],
            "segment": row["segment"],
            "channel": row["channel"],
            "region": row["region"],
            "status": "active" if conversions >= 1 else "paused",
            "lastUpdated": last_updated_str,
            "actualSpend": round(spend, 2),
            "actualImpressions": impressions,
            "actualClicks": clicks,
            "actualConversions": round(conversions, 2),
            "actualConversionValue": round(conversion_value, 2),
            "spend": round(spend, 2),
            "impressions": impressions,
            "clicks": clicks,
            "conversions": round(conversions, 2),
            "conversionValue": round(conversion_value, 2),
            "roi": round(roi, 2),
            "roas": round(roas, 2),
            "ctr": round(ctr, 2),
            "cvr": round(cvr, 2),
            "recommendedSpend": round(spend * (1 + rec_change / 100), 2),
            "recommendedChange": rec_change,
          }
        )

      summary = {
        "totalSpend": round(total_spend, 2),
        "totalImpressions": total_impressions,
        "totalClicks": total_clicks,
        "totalConversions": round(total_conversions, 2),
        "totalConversionValue": round(total_conversion_value, 2),
        "avgROI": round(
          (total_conversion_value - total_spend) / total_spend if total_spend else 0, 2
        ),
        "avgROAS": round(
          total_conversion_value / total_spend if total_spend else 0, 2
        ),
      }

      # Pre-calculate contextual signals first (holiday_context needed for ML)
      hist_context = self._historical_context(week, summary)
      holiday_context = _holiday_context_for_week(week)
      # Trend/news signal: Tellis(2004) media context + Vakratsas & Ambler(1999)
      trend_signal = compute_trend_signal(week)
      trend_context_dict = {
        "roiMultiplier":   trend_signal.roi_multiplier,
        "spendMultiplier": trend_signal.spend_multiplier,
        "avgRelevance":    trend_signal.avg_relevance,
        "topSource":       trend_signal.top_source,
        "signalCount":     trend_signal.signal_count,
        "citations":       trend_signal.citations,
      }
      scenario_insights = _seed_scenario_insights(week, holiday_context)

      # ML predictions with holiday + trend ROI multipliers
      predictions, metadata = ml.generate_predictions(
        campaigns,
        holiday_context=holiday_context,
        trend_context=trend_context_dict,
      )
      prediction_map = {p["campaignId"]: p for p in predictions}
      for campaign in campaigns:
        pred = prediction_map.get(campaign["id"])
        if pred:
          campaign["predictedROI"] = pred["predictedROI"]
          campaign["predictedROAS"] = pred["predictedROAS"]
          campaign["confidenceScore"] = pred["confidenceScore"]
          if pred.get("holidayEffect"):
            campaign["holidayEffect"] = pred["holidayEffect"]
          if pred.get("trendEffect"):
            campaign["trendEffect"] = pred["trendEffect"]

      constraints = _default_constraints(total_spend, len(campaigns))
      history_entries = history_service.seed_history(week, summary)

      # Create baseline campaigns with original spend values (before optimization recommendations)
      baseline_campaigns = copy.deepcopy(campaigns)
      for campaign in baseline_campaigns:
        # Reset recommendedSpend to original spend and recommendedChange to 0
        campaign["recommendedSpend"] = campaign["spend"]
        campaign["recommendedChange"] = 0
      
      # LLM analysis is lazy-loaded (generated only when week is selected)
      self.week_states[week] = {
        "week": week,
        "campaigns": campaigns,
        "baselineCampaigns": baseline_campaigns,
        "summary": summary,
        "constraints": constraints,
        "flowStatus": _default_flow_status(week),
        "history": history_entries,
        "llmAnalysis": None,  # Lazy loading - generated on request
        "mlMetadata": metadata,
        "_historical_context": hist_context,
        "holidayContext": holiday_context,
        "trendSignal": trend_context_dict,
        "scenarioInsights": scenario_insights,
      }
      self.week_summaries[week] = {
        "week": week,
        "startDate": _week_dates(week)[0],
        "endDate": _week_dates(week)[1],
        "totalSpend": summary["totalSpend"],
        "totalConversions": summary["totalConversions"],
        "totalConversionValue": summary["totalConversionValue"],
        "status": "planning",
      }
      self.optimization_counts[week] = 0

  def reload_from_disk(self) -> Dict:
    """Dataset/weekly/ 폴더를 스캔하여 신규 CSV 파일 발견 시 전체 리로드.

    Returns:
        {
            "reloaded": bool,       # 실제로 리로드 발생 여부
            "newWeeks": List[str],  # 새로 발견된 주차 목록
            "totalWeeks": int,      # 리로드 후 총 주차 수
        }
    """
    if not self.weekly_dataset_dir or not self.weekly_dataset_dir.exists():
      return {"reloaded": False, "newWeeks": [], "totalWeeks": len(self.week_summaries)}

    # 현재 파일 시스템의 주차 목록
    current_files = {
      f.stem
      for f in self.weekly_dataset_dir.glob("*.csv")
      if "-W" in f.stem and not f.name.startswith("_")
    }
    loaded_weeks = set(self.week_summaries.keys())
    new_weeks = sorted(current_files - loaded_weeks)

    if not new_weeks:
      return {"reloaded": False, "newWeeks": [], "totalWeeks": len(self.week_summaries)}

    print(f"🔄 [DataRepository] 신규 주차 감지: {new_weeks} — 전체 리로드 시작")
    # 기존 상태 초기화 후 전체 재로드
    self.week_states.clear()
    self.week_summaries.clear()
    self.optimization_counts.clear()
    self._load()

    print(f"✅ [DataRepository] 리로드 완료: {len(self.week_summaries)}주 로드됨")
    return {
      "reloaded": True,
      "newWeeks": new_weeks,
      "totalWeeks": len(self.week_summaries),
    }

  def get_data_status(self) -> Dict:
    """현재 로드된 데이터 상태 정보 반환."""
    weeks = sorted(self.week_summaries.keys())
    return {
      "adapter": "csv" if self.use_weekly_files else "single_file",
      "weeklyDir": str(self.weekly_dataset_dir) if self.weekly_dataset_dir else None,
      "weeksLoaded": len(weeks),
      "earliestWeek": weeks[0] if weeks else None,
      "latestWeek": weeks[-1] if weeks else None,
    }

  def _historical_context(self, week: str, summary: Dict) -> Dict:
    weeks_sorted = sorted(list(self.week_summaries.keys()) + [week])
    idx = weeks_sorted.index(week)
    if idx == 0 or len(self.week_summaries) == 0:
      return {
        "weekOverWeekChange": 0,
        "seasonalPattern": _seasonal_pattern(week),
        "anomalies": [],
      }
    prev_week = weeks_sorted[idx - 1]
    prev_summary = self.week_summaries.get(prev_week)
    if not prev_summary:
      return {
        "weekOverWeekChange": 0,
        "seasonalPattern": _seasonal_pattern(week),
        "anomalies": [],
      }
    prev_spend = prev_summary.get("totalSpend", 0)
    change = (
      ((summary["totalSpend"] - prev_spend) / prev_spend) * 100
      if prev_spend
      else 0
    )
    return {
      "weekOverWeekChange": round(change, 2),
      "seasonalPattern": _seasonal_pattern(week),
      "anomalies": [],
    }

  def _get_previous_week(self, week: str) -> str | None:
    weeks_sorted = sorted(self.week_states.keys())
    if week not in weeks_sorted:
      return None
    idx = weeks_sorted.index(week)
    if idx == 0:
      return None
    return weeks_sorted[idx - 1]

  def _calculate_plan_metrics(self, campaigns: List[Dict], use_recommended: bool = False) -> Dict:
    if not campaigns:
      return {
        "spend": 0.0,
        "conversions": 0.0,
        "conversionValue": 0.0,
        "roi": 0.0,
        "roas": 0.0,
      }
    
    # Baseline uses actual spend, Optimized uses recommendedSpend
    if use_recommended:
      total_spend = sum(c.get("recommendedSpend", c.get("spend", 0)) for c in campaigns)
    else:
      total_spend = sum(c.get("spend", 0) for c in campaigns)
    
    # Calculate projected conversions and conversion value based on recommended changes
    total_conv = 0
    total_value = 0
    
    for c in campaigns:
      base_conv = c.get("conversions", 0)
      base_value = c.get("conversionValue", 0)
      
      # If using recommended values and there's a change, project the impact
      if use_recommended and "recommendedChange" in c and c.get("recommendedChange") != 0:
        # Assume 85% efficiency: 10% spend increase → 8.5% conversion increase
        change_factor = 1 + (c.get("recommendedChange", 0) / 100) * 0.85
        total_conv += base_conv * change_factor
        total_value += base_value * change_factor
      else:
        total_conv += base_conv
        total_value += base_value
    
    roi = (
      (total_value - total_spend) / total_spend if total_spend else 0
    )
    roas = total_value / total_spend if total_spend else 0
    return {
      "spend": round(total_spend, 2),
      "conversions": round(total_conv, 2),
      "conversionValue": round(total_value, 2),
      "roi": round(roi, 2),
      "roas": round(roas, 2),
    }

  def _fallback_forward_comment(self, state: Dict) -> str:
    holiday = state.get("holidayContext")
    scenario = (state.get("scenarioInsights") or [])[-1] if state.get("scenarioInsights") else None
    pieces = []
    if holiday:
      pieces.append(
        f"{holiday['name']} on {holiday['date']} typically boosts nail gifting demand; "
        "front-load spend on high-intent social + retargeted search."
      )
    if scenario:
      pieces.append(scenario["text"])
    if not pieces:
      return "Maintain steady spend; no major seasonal events detected in the next 3 weeks."
    return " ".join(pieces)

  def _build_scenario_review(self, week: str, campaigns: List[Dict] | None = None) -> Dict:
    state = self.week_states.get(week)
    if not state:
      return {
        "plans": [],
        "legend": [],
        "llmComment": "No data available",
        "lastUpdated": _get_week_datetime(week).isoformat(),
      }
    current_campaigns = campaigns or state["campaigns"]
    baseline_campaigns = state.get("baselineCampaigns") or current_campaigns
    
    plans: List[Dict] = []
    # Baseline: use original spend values (use_recommended=False)
    baseline_metrics = self._calculate_plan_metrics(baseline_campaigns, use_recommended=False)
    baseline_metrics["label"] = "Baseline Plan"
    plans.append(baseline_metrics)
    # Optimized: use recommendedSpend values (use_recommended=True)
    optimized_metrics = self._calculate_plan_metrics(current_campaigns, use_recommended=True)
    optimized_metrics["label"] = "AI Optimized Plan"
    plans.append(optimized_metrics)
    prev_week = self._get_previous_week(week)
    if prev_week and prev_week in self.week_states:
      prev_metrics = self._calculate_plan_metrics(self.week_states[prev_week]["campaigns"])
      prev_metrics["label"] = f"Prev Week {prev_week.split('-W')[-1]}"
      plans.append(prev_metrics)
    legend = [
      "Baseline Plan · Before manual optimization",
      "AI Optimized Plan · EDMOND + constraint aware recommendation",
    ]
    if prev_week:
      legend.append("Prev Week · Realized benchmark for WoW deltas")
    analysis = state.get("llmAnalysis") or {}
    llm_comment = analysis.get("forwardLook") or self._fallback_forward_comment(state)
    return {
      "plans": plans,
      "legend": legend,
      "llmComment": llm_comment,
      "lastUpdated": _get_week_datetime(week).isoformat(),
    }

  def _ensure_llm_analysis(self, week: str) -> Dict:
    state = self.week_states[week]
    if state["llmAnalysis"] is None:
      hist_context = state.get("_historical_context")
      analysis = llm.generate_llm_analysis(
        week,
        state["campaigns"],
        state["summary"],
        hist_context,
        state.get("holidayContext"),
        state.get("scenarioInsights"),
        constraints=state.get("constraints"),
      )
      state["llmAnalysis"] = analysis
    return state["llmAnalysis"]

  def _regenerate_llm_analysis(self, week: str) -> Dict:
    state = self.week_states[week]
    hist_context = state.get("_historical_context")
    analysis = llm.generate_llm_analysis(
      week,
      state["campaigns"],
      state["summary"],
      hist_context,
      state.get("holidayContext"),
      state.get("scenarioInsights"),
      constraints=state.get("constraints"),
    )
    state["llmAnalysis"] = analysis
    return analysis

  def _mark_scenarios_applied(self, week: str) -> None:
    state = self.week_states.get(week)
    if not state:
      return
    for insight in state.get("scenarioInsights", []):
      insight["applied"] = True

  def add_scenario_insight(self, week: str, payload: ScenarioInsightRequest):
    state = self.week_states.get(week)
    if not state:
      raise ValueError(f"Week {week} not found")
    text = payload.text.strip()
    if not text:
      raise ValueError("Scenario text cannot be empty")
    entry = {
      "id": str(uuid4()),
      "text": text,
      "category": payload.category,
      "source": "user",
      "createdAt": _get_week_datetime(week).isoformat(),
      "applied": False,
    }
    state.setdefault("scenarioInsights", []).append(entry)
    analysis = self._regenerate_llm_analysis(week)
    review = self._build_scenario_review(week)
    return state["scenarioInsights"], review, analysis

  def forecast_future_week(self, target_week: str, lookback_weeks: int = 4) -> Dict:
    """
    Forecast budget and performance for a future week using historical patterns.
    
    Args:
      target_week: Target week to forecast (e.g., "2024-W48")
      lookback_weeks: Number of historical weeks to analyze (default: 4)
    
    Returns:
      Dictionary with forecasted campaigns and metadata
    """
    # Validate target week format
    if not target_week or "-W" not in target_week:
      raise ValueError(f"Invalid target week format: {target_week}. Expected format: YYYY-Www")
    
    # Get available historical weeks
    available_weeks = sorted(self.week_states.keys())
    
    if not available_weeks:
      raise ValueError("No historical data available for forecasting")
    
    # Prepare historical weeks data for forecaster
    historical_weeks = {}
    for week in available_weeks[-lookback_weeks:]:
      state = self.week_states.get(week)
      if state and state.get("campaigns"):
        historical_weeks[week] = copy.deepcopy(state)
    
    if len(historical_weeks) < 2:
      raise ValueError(f"Insufficient historical data: need at least 2 weeks, found {len(historical_weeks)}")
    
    # Call forecaster service
    forecasted_campaigns, metadata = forecaster.forecast_future_week(
      historical_weeks=historical_weeks,
      target_week=target_week,
      lookback_weeks=lookback_weeks
    )
    
    # Generate forecast summary using forecaster
    summary = forecaster.generate_forecast_summary(forecasted_campaigns, metadata)
    
    return {
      "targetWeek": target_week,
      "campaigns": forecasted_campaigns,
      "summary": summary,
      "metadata": metadata,
      "historicalWeeks": list(historical_weeks.keys()),
      "generatedAt": _get_week_datetime(target_week).isoformat(),
    }

  def list_weeks(self) -> WeeksResponse:
    weeks = [
      WeekSummary(**details)
      for week, details in sorted(self.week_summaries.items())
    ]
    default_week = weeks[-1].week if weeks else ""
    return WeeksResponse(weeks=weeks, defaultWeek=default_week)

  def get_week_snapshot(self, week: str) -> WeekSnapshot:
    state = self.week_states.get(week)
    if not state:
      raise ValueError(f"Week {week} not found")
    analysis = self._ensure_llm_analysis(week)
    scenario_review = self._build_scenario_review(week)
    
    # Get trends for this specific week
    from app.services.trend_feed import get_trends_for_week
    week_trends = get_trends_for_week(week)
    
    # Auto-generate next week forecast
    forecasted_next_week = None
    try:
      next_week = _get_next_week(week)
      # Only forecast if next week doesn't exist in historical data
      if next_week not in self.week_states:
        forecast_result = self.forecast_future_week(next_week, lookback_weeks=4)
        forecasted_next_week = forecast_result
    except Exception as e:
      print(f"⚠️  Could not generate next week forecast: {e}")
    
    snapshot_data = {
      "week": week,
      "campaigns": [campaign for campaign in state["campaigns"]],
      "summary": SummaryMetrics(**state["summary"]),
      "constraints": ConstraintPayload(**state["constraints"]),
      "flowStatus": FlowStatus(**state["flowStatus"]),
      "history": [HistoryEntry(**entry) for entry in state["history"]],
      "llmAnalysis": LLMAnalysis(**analysis),
      "optimizationCount": self.optimization_counts.get(week, 0),
      "scenarioInsights": state.get("scenarioInsights", []),
      "scenarioReview": scenario_review,
      "weekTrends": week_trends,
      "holidayContext": state.get("holidayContext"),
      "trendSignal": state.get("trendSignal"),
    }
    
    # Add forecasted next week if available
    if forecasted_next_week:
      # [W44 최적화] 예측된 W44 캠페인에 recommendedSpend 추가
      # 이를 통해 "W44 최적 배분 추천"을 Scenario Analysis 탭에서 제공
      try:
        forecast_campaigns = forecasted_next_week.get("campaigns", [])
        constraints_dict = state["constraints"]
        if forecast_campaigns and isinstance(constraints_dict, dict):
          opt_camps, _, _ = optimizer.run_optimization(forecast_campaigns, constraints_dict)
          forecasted_next_week["campaigns"] = opt_camps
          forecasted_next_week["optimized"] = True
      except Exception as _opt_err:
        print(f"⚠️  W44 forecast optimization skipped: {_opt_err}")
        forecasted_next_week["optimized"] = False
      snapshot_data["forecastedNextWeek"] = forecasted_next_week
    
    return WeekSnapshot(**snapshot_data)

  def optimize_week(self, week: str, payload: OptimizeRequest, period: int = 1) -> OptimizationResult:
    # Get the appropriate snapshot based on period
    if period > 1:
      snapshot = self.get_aggregated_weeks(week, period)
      week_key = f"{week}-p{period}"  # Use composite key for aggregated periods
      # Convert CampaignRecord objects to dicts for optimizer
      campaigns_dict = [c.model_dump() if hasattr(c, 'model_dump') else c for c in snapshot.campaigns]
    else:
      state = self.week_states.get(week)
      if not state:
        raise ValueError(f"Week {week} not found")
      snapshot = self.get_week_snapshot(week)
      week_key = week
      # Get campaigns from state (already dicts)
      campaigns_dict = state["campaigns"]

    optimized, metrics, notes = optimizer.run_optimization(
      campaigns_dict,
      payload.constraints.model_dump(),
      holiday_context=state.get("holidayContext") if period == 1 else None,
      trend_context=state.get("trendSignal") if period == 1 else None,
    )
    
    # Update state for single week or store aggregated result
    if period == 1:
      state = self.week_states[week]
      state["campaigns"] = optimized
      state["constraints"] = payload.constraints.model_dump()
      state["flowStatus"]["constraintApplication"] = "complete"
      state["flowStatus"]["optimization"] = "complete"
      state["flowStatus"]["metadata"]["constraintApplication"] = {
        "endTime": _get_week_datetime(week).isoformat()
      }
      state["flowStatus"]["metadata"]["optimization"] = {
        "endTime": _get_week_datetime(week).isoformat()
      }
      self.optimization_counts[week] = self.optimization_counts.get(week, 0) + 1
      history_entry = history_service.create_optimization_entry(
        week, metrics.get("improvementPercent", 0)
      )
      state["history"].insert(0, history_entry)
      self._mark_scenarios_applied(week)
      state["llmAnalysis"] = llm.generate_llm_analysis(
        week,
        optimized,
        state["summary"],
        self._historical_context(week, state["summary"]),
        state.get("holidayContext"),
        state.get("scenarioInsights"),
        constraints=payload.constraints.model_dump(),
      )
      scenario_review = self._build_scenario_review(week, optimized)
      flow_status = FlowStatus(**state["flowStatus"])
    else:
      # For aggregated periods, create temporary state
      history_entry = history_service.create_optimization_entry(
        week_key, metrics.get("improvementPercent", 0)
      )
      # Generate LLM analysis for aggregated period
      summary_dict = snapshot.summary.model_dump() if hasattr(snapshot.summary, 'model_dump') else snapshot.summary
      llm_analysis = llm.generate_llm_analysis(
        snapshot.week,
        optimized,
        summary_dict,
        {"weekOverWeekChange": 0, "seasonalPattern": f"{period}-week aggregate", "anomalies": []},
        None,
        None,
        constraints=payload.constraints.model_dump(),
      )
      scenario_review = self._build_scenario_review(week, optimized)
      flow_status = FlowStatus(
        dataIngestion="complete",
        mlPrediction="complete",
        llmExplanation="complete",
        constraintApplication="complete",
        optimization="complete",
        humanApproval="pending",
        metadata={}
      )
      self.optimization_counts[week_key] = self.optimization_counts.get(week_key, 0) + 1
    
    return OptimizationResult(
      optimizedCampaigns=optimized,
      totalMetrics=metrics,
      constraintNotes=notes,
      flowStatus=flow_status,
      historyEntry=HistoryEntry(**history_entry),
      optimizationCount=self.optimization_counts.get(week_key, 1),
      llmAnalysis=LLMAnalysis(**llm_analysis) if period > 1 else LLMAnalysis(**state["llmAnalysis"]),
      scenarioInsights=[],
      scenarioReview=scenario_review,
    )

  def approve_week(self, week: str, payload: ApproveRequest, period: int = 1) -> ApprovalResponse:
    week_key = f"{week}-p{period}" if period > 1 else week
    
    if period == 1:
      state = self.week_states.get(week)
      if not state:
        raise ValueError(f"Week {week} not found")
      state["flowStatus"]["humanApproval"] = "complete" if payload.approved else "pending"
      entry = history_service.create_approval_entry(week, payload.approved, payload.notes)
      state["history"].insert(0, entry)
      flow_status = FlowStatus(**state["flowStatus"])
    else:
      # For aggregated periods, create approval entry but don't modify state
      entry = history_service.create_approval_entry(week_key, payload.approved, payload.notes)
      flow_status = FlowStatus(
        dataIngestion="complete",
        mlPrediction="complete",
        llmExplanation="complete",
        constraintApplication="complete",
        optimization="complete",
        humanApproval="complete" if payload.approved else "pending",
        metadata={}
      )
    
    return ApprovalResponse(
      flowStatus=flow_status,
      historyEntry=HistoryEntry(**entry),
    )

  def get_aggregated_weeks(self, end_week: str, period: int) -> WeekSnapshot:
    """
    Aggregate data from multiple consecutive weeks ending at end_week.
    
    Args:
      end_week: The last week in the period (e.g., "2025-W32")
      period: Number of weeks to aggregate (2-4)
    
    Returns:
      WeekSnapshot with aggregated campaigns and summary
    """
    weeks_sorted = sorted(self.week_states.keys())
    if end_week not in weeks_sorted:
      raise ValueError(f"Week {end_week} not found")
    
    end_idx = weeks_sorted.index(end_week)
    start_idx = max(0, end_idx - period + 1)
    weeks_to_aggregate = weeks_sorted[start_idx:end_idx + 1]
    
    if len(weeks_to_aggregate) < period:
      # Not enough historical weeks, adjust period
      period = len(weeks_to_aggregate)
    
    print(f"🔄 Aggregating {period} weeks: {weeks_to_aggregate}")
    
    # Aggregate campaigns by unique key (campaign, segment, channel, region)
    campaign_map: Dict[str, Dict] = {}
    all_histories = []
    
    for week in weeks_to_aggregate:
      state = self.week_states[week]
      for campaign in state["campaigns"]:
        # Create unique key excluding week-specific ID
        key = f"{campaign['campaign']}-{campaign['segment']}-{campaign['channel']}-{campaign['region']}"
        
        if key not in campaign_map:
          # Initialize with first occurrence
          campaign_map[key] = {
            "id": f"{end_week}-agg{period}-{_slugify(key)}",
            "week": f"{weeks_to_aggregate[0]} to {end_week}",
            "campaign": campaign["campaign"],
            "segment": campaign["segment"],
            "channel": campaign["channel"],
            "region": campaign["region"],
            "status": campaign["status"],
            "lastUpdated": campaign["lastUpdated"],
            "actualSpend": 0,
            "actualImpressions": 0,
            "actualClicks": 0,
            "actualConversions": 0,
            "actualConversionValue": 0,
            "spend": 0,
            "impressions": 0,
            "clicks": 0,
            "conversions": 0,
            "conversionValue": 0,
            "recommendedSpend": 0,
            "count": 0,  # Track number of weeks
          }
        
        # Aggregate metrics
        agg = campaign_map[key]
        agg["actualSpend"] += campaign["actualSpend"]
        agg["actualImpressions"] += campaign["actualImpressions"]
        agg["actualClicks"] += campaign["actualClicks"]
        agg["actualConversions"] += campaign["actualConversions"]
        agg["actualConversionValue"] += campaign["actualConversionValue"]
        agg["spend"] += campaign["spend"]
        agg["impressions"] += campaign["impressions"]
        agg["clicks"] += campaign["clicks"]
        agg["conversions"] += campaign["conversions"]
        agg["conversionValue"] += campaign["conversionValue"]
        agg["recommendedSpend"] += campaign["recommendedSpend"]
        agg["count"] += 1
        agg["lastUpdated"] = max(agg["lastUpdated"], campaign["lastUpdated"])
      
      # Collect all history entries
      all_histories.extend(state["history"])
    
    # Calculate derived metrics for each aggregated campaign
    aggregated_campaigns = []
    for key, agg in campaign_map.items():
      spend = agg["spend"]
      impressions = agg["impressions"]
      clicks = agg["clicks"]
      conversions = agg["conversions"]
      conversion_value = agg["conversionValue"]
      
      # Calculate ROI, ROAS, CTR, CVR
      roi = (conversion_value - spend) / spend if spend > 0 else 0
      roas = conversion_value / spend if spend > 0 else 0
      ctr = (clicks / impressions) * 100 if impressions > 0 else 0
      cvr = (conversions / clicks) * 100 if clicks > 0 else 0
      
      # Recommended change based on aggregated ROI
      if roi > 4:
        rec_change = 20
      elif roi > 3:
        rec_change = 12
      elif roi > 2:
        rec_change = 5
      elif roi < 1:
        rec_change = -20
      elif roi < 1.5:
        rec_change = -10
      else:
        rec_change = 0
      
      aggregated_campaigns.append({
        "id": agg["id"],
        "week": agg["week"],
        "campaign": agg["campaign"],
        "segment": agg["segment"],
        "channel": agg["channel"],
        "region": agg["region"],
        "status": agg["status"],
        "lastUpdated": agg["lastUpdated"],
        "actualSpend": round(agg["actualSpend"], 2),
        "actualImpressions": agg["actualImpressions"],
        "actualClicks": agg["actualClicks"],
        "actualConversions": round(agg["actualConversions"], 2),
        "actualConversionValue": round(agg["actualConversionValue"], 2),
        "spend": round(spend, 2),
        "impressions": impressions,
        "clicks": clicks,
        "conversions": round(conversions, 2),
        "conversionValue": round(conversion_value, 2),
        "roi": round(roi, 2),
        "roas": round(roas, 2),
        "ctr": round(ctr, 2),
        "cvr": round(cvr, 2),
        "recommendedSpend": round(agg["recommendedSpend"] / agg["count"], 2),
        "recommendedChange": rec_change,
        "predictedROI": round(roi, 2),  # Use actual ROI as prediction
        "predictedROAS": round(roas, 2),  # Use actual ROAS as prediction
        "confidenceScore": 0.85,  # Higher confidence for aggregated data
      })
    
    # Calculate aggregated summary metrics
    total_spend = sum(c["spend"] for c in aggregated_campaigns)
    total_impressions = sum(c["impressions"] for c in aggregated_campaigns)
    total_clicks = sum(c["clicks"] for c in aggregated_campaigns)
    total_conversions = sum(c["conversions"] for c in aggregated_campaigns)
    total_conversion_value = sum(c["conversionValue"] for c in aggregated_campaigns)
    
    summary = {
      "totalSpend": round(total_spend, 2),
      "totalImpressions": total_impressions,
      "totalClicks": total_clicks,
      "totalConversions": round(total_conversions, 2),
      "totalConversionValue": round(total_conversion_value, 2),
      "avgROI": round(
        (total_conversion_value - total_spend) / total_spend if total_spend > 0 else 0, 2
      ),
      "avgROAS": round(
        total_conversion_value / total_spend if total_spend > 0 else 0, 2
      ),
    }
    
    # Use end week's state as base
    end_state = self.week_states[end_week]
    
    # Generate LLM analysis for aggregated period
    print(f"🔄 Generating LLM analysis for aggregated period...")
    hist_context = {
      "weekOverWeekChange": 0,  # Not applicable for aggregated periods
      "seasonalPattern": f"Multi-week period ({period} weeks)",
      "anomalies": [],
    }
    
    try:
      llm_analysis = llm.generate_llm_analysis(
        f"{weeks_to_aggregate[0]} to {end_week}",
        aggregated_campaigns,
        summary,
        hist_context,
        end_state.get("holidayContext"),
        end_state.get("scenarioInsights"),
        constraints=end_state.get("constraints"),
      )
      print(f"✅ LLM analysis ready for aggregated period")
    except Exception as e:
      print(f"❌ LLM generation failed: {e}")
      llm_analysis = {
        "summary": f"Aggregated analysis for {period} weeks ending {end_week}",
        "topPerformers": [],
        "riskySegments": [],
        "budgetRecommendations": [],
        "anomalies": [],
        "keyInsights": [f"Data aggregated from {period} consecutive weeks"],
        "generatedAt": _get_week_datetime(week).isoformat(),
      }
    
    # Sort history by timestamp (most recent first)
    all_histories.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    
    scenario_review = {
      "plans": [
        {
          **self._calculate_plan_metrics(aggregated_campaigns),
          "label": f"{period}-Week Aggregate",
        }
      ],
      "legend": ["Aggregate plan · averaged across selected weeks"],
      "llmComment": llm_analysis.get("forwardLook")
      if llm_analysis.get("forwardLook")
      else "Aggregate perspective for multi-week planning window.",
      "lastUpdated": _get_week_datetime(end_week).isoformat(),
    }

    return WeekSnapshot(
      week=f"{weeks_to_aggregate[0]} to {end_week} ({period} weeks)",
      campaigns=aggregated_campaigns,
      summary=SummaryMetrics(**summary),
      constraints=ConstraintPayload(**end_state["constraints"]),
      flowStatus=FlowStatus(**end_state["flowStatus"]),
      history=[HistoryEntry(**entry) for entry in all_histories[:10]],  # Limit to 10 most recent
      llmAnalysis=LLMAnalysis(**llm_analysis),
      optimizationCount=sum(self.optimization_counts.get(w, 0) for w in weeks_to_aggregate),
      scenarioInsights=end_state.get("scenarioInsights", []),
      scenarioReview=scenario_review,
    )
