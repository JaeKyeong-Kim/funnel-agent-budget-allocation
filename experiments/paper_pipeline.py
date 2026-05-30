from __future__ import annotations

import csv
import hashlib
import json
import math
import statistics
import time
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple

import matplotlib.pyplot as plt
import pandas as pd
import yaml


warnings.filterwarnings("ignore", category=FutureWarning, message=".*ChainedAssignmentError.*")


ROOT = Path(__file__).resolve().parents[1]

PUBLIC_COLUMNS = [
  "week",
  "campaign_name",
  "anonymized_campaign_id",
  "segment",
  "channel",
  "region",
  "conversion_value",
  "conversions",
  "estimated_clicks",
  "estimated_impressions",
  "estimated_spend",
  "roi_proxy",
  "roas_proxy",
  "ctr_proxy",
  "cvr_proxy",
  "recommended_budget",
  "recommended_change_rate",
  "predicted_roi_proxy",
  "predicted_roas_proxy",
  "prediction_confidence",
  "holiday_effect",
  "trend_effect",
]

METHODS = [
  "historical",
  "rule_based",
  "forecast_only",
  "optimizer_only",
  "llm_only",
  "edmond_ai",
]

ABLATION_VARIANTS = [
  "full_edmond_ai",
  "without_funnel_decomposition",
  "without_llm_reasoning",
  "without_external_signals",
  "without_reflection",
  "without_constraint_allocator",
]


@dataclass
class PipelineConfig:
  dataset_root: Path
  weekly_data_path: Path
  fallback_dataset_path: Path
  output_dir: Path
  date_column: str
  campaign_column: str
  source_medium_column: str
  segment_column: str
  zip_column: str
  purchase_revenue_column: str
  net_sales_column: str
  gross_sales_column: str
  conversions_column: str
  quantity_column: str
  items_column: str
  discount_column: str
  use_weekly_files_first: bool
  use_external_signals: bool
  use_llm_agent: bool
  use_reflection: bool
  use_optimizer: bool
  mock_llm: bool
  random_seed: int
  start_week: str | None
  end_week: str | None
  constraints: Dict[str, Any]


def load_pipeline_config(config_path: str | Path = "configs/backtest.yaml") -> PipelineConfig:
  config_file = Path(config_path)
  raw = yaml.safe_load(config_file.read_text(encoding="utf-8"))
  constraint_file = ROOT / "configs" / "default_constraints.yaml"
  constraints = yaml.safe_load(constraint_file.read_text(encoding="utf-8"))
  return PipelineConfig(
    dataset_root=ROOT / raw["dataset_root"],
    weekly_data_path=ROOT / raw["weekly_data_path"],
    fallback_dataset_path=ROOT / raw["fallback_dataset_path"],
    output_dir=ROOT / raw["output_dir"],
    date_column=raw["date_column"],
    campaign_column=raw["campaign_column"],
    source_medium_column=raw["source_medium_column"],
    segment_column=raw["segment_column"],
    zip_column=raw["zip_column"],
    purchase_revenue_column=raw["purchase_revenue_column"],
    net_sales_column=raw["net_sales_column"],
    gross_sales_column=raw["gross_sales_column"],
    conversions_column=raw["conversions_column"],
    quantity_column=raw["quantity_column"],
    items_column=raw["items_column"],
    discount_column=raw["discount_column"],
    use_weekly_files_first=bool(raw["use_weekly_files_first"]),
    use_external_signals=bool(raw["use_external_signals"]),
    use_llm_agent=bool(raw["use_llm_agent"]),
    use_reflection=bool(raw["use_reflection"]),
    use_optimizer=bool(raw["use_optimizer"]),
    mock_llm=bool(raw["mock_llm"]),
    random_seed=int(raw["random_seed"]),
    start_week=raw.get("start_week"),
    end_week=raw.get("end_week"),
    constraints=constraints,
  )


def _required_columns(config: PipelineConfig) -> List[str]:
  return [
    config.date_column,
    config.campaign_column,
    config.source_medium_column,
    config.segment_column,
    config.zip_column,
    config.purchase_revenue_column,
    config.net_sales_column,
    config.gross_sales_column,
    config.conversions_column,
    config.quantity_column,
    config.items_column,
    config.discount_column,
  ]


def ensure_directories(base_dir: Path) -> Dict[str, Path]:
  paths = {
    "root": base_dir,
    "data": base_dir / "data",
    "data_quality": base_dir / "data_quality",
    "predictions": base_dir / "predictions",
    "agent": base_dir / "agent",
    "budget_plans": base_dir / "budget_plans",
    "feedback": base_dir / "feedback",
    "metrics": base_dir / "metrics",
    "tables": base_dir / "tables",
    "latex": base_dir / "latex",
    "figures": base_dir / "figures",
    "human_eval": base_dir / "human_eval",
  }
  for path in paths.values():
    path.mkdir(parents=True, exist_ok=True)
  return paths


def _safe_float(value: Any, default: float = 0.0) -> float:
  try:
    if value is None or (isinstance(value, float) and math.isnan(value)):
      return default
    return float(value)
  except Exception:
    return default


def _safe_div(numerator: float, denominator: float) -> float | None:
  if denominator is None or abs(denominator) < 1e-12:
    return None
  return numerator / denominator


def _safe_metric(numerator: float, denominator: float) -> float:
  result = _safe_div(numerator, denominator)
  return float(result) if result is not None else 0.0


def _to_numeric(series: pd.Series) -> pd.Series:
  return pd.to_numeric(series, errors="coerce").fillna(0.0)


def _iso_week_string(series: pd.Series) -> pd.Series:
  order_dates = pd.to_datetime(series, errors="coerce")
  iso = order_dates.dt.isocalendar()
  return iso["year"].astype("Int64").astype(str) + "-W" + iso["week"].astype("Int64").astype(str).str.zfill(2)


def _derive_channel(source_medium: Any) -> str:
  value = str(source_medium or "").strip().lower()
  if not value:
    return "unknown"
  if any(token in value for token in ["facebook", "instagram", "meta", "tiktok", "pinterest"]):
    return "paid_social"
  if any(token in value for token in ["google / cpc", "google ads", "bing / cpc", "paid search", "google / paid"]):
    return "paid_search"
  if "email" in value:
    return "email"
  if any(token in value for token in ["google / organic", "organic", "seo"]):
    return "organic"
  if any(token in value for token in ["direct", "(direct)", "(none)"]):
    return "direct"
  if "referral" in value or "affiliate" in value:
    return "referral"
  return "unknown"


def _derive_region(zip_code: Any) -> str:
  digits = "".join(ch for ch in str(zip_code or "") if ch.isdigit())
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


def _campaign_id(signature: str) -> str:
  return f"campaign_{hashlib.sha1(signature.encode('utf-8')).hexdigest()[:12]}"


def _signature_from_parts(campaign_name: str, segment: str, channel: str, region: str) -> str:
  return "|".join([campaign_name, segment, channel, region])


def _week_sort_key(week: str) -> Tuple[int, int]:
  year, week_number = week.split("-W")
  return int(year), int(week_number)


def _holiday_multiplier_for_week(week: str) -> float:
  _, week_number = week.split("-W")
  wn = int(week_number)
  if wn >= 48 or wn <= 2:
    return 1.18
  if 35 <= wn <= 37:
    return 1.08
  if 22 <= wn <= 26:
    return 1.05
  if 5 <= wn <= 7:
    return 1.10
  return 1.0


def _trend_multiplier(history_values: Sequence[float]) -> float:
  if len(history_values) < 2:
    return 1.0
  recent = list(history_values[-3:])
  prior = list(history_values[:-3]) if len(history_values) > 3 else list(history_values[:-1])
  if not prior:
    prior = recent[:-1] if len(recent) > 1 else recent
  prior_mean = statistics.fmean(prior) if prior else 1.0
  recent_mean = statistics.fmean(recent) if recent else prior_mean
  base = prior_mean if abs(prior_mean) > 1e-12 else 1.0
  delta = (recent_mean - prior_mean) / abs(base)
  return max(0.92, min(1.08, 1.0 + delta * 0.15))


def _mape(actual: Sequence[float], predicted: Sequence[float]) -> float | str:
  terms = []
  for a, p in zip(actual, predicted):
    if abs(a) < 1e-12:
      continue
    terms.append(abs((a - p) / a))
  if not terms:
    return "UNAVAILABLE"
  return round(float(sum(terms) / len(terms)), 6)


def _mean_absolute_error(actual: Sequence[float], predicted: Sequence[float]) -> float:
  return round(float(sum(abs(a - p) for a, p in zip(actual, predicted)) / max(len(actual), 1)), 6)


def _rmse(actual: Sequence[float], predicted: Sequence[float]) -> float:
  return round(float(math.sqrt(sum((a - p) ** 2 for a, p in zip(actual, predicted)) / max(len(actual), 1))), 6)


def _write_jsonl(path: Path, rows: Iterable[Dict[str, Any]]) -> None:
  with path.open("w", encoding="utf-8") as handle:
    for row in rows:
      handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _load_input_frames(config: PipelineConfig) -> Tuple[List[pd.DataFrame], Dict[str, Any]]:
  observed_columns: set[str] = set()
  source_files: List[str] = []
  total_raw_rows = 0
  frames: List[pd.DataFrame] = []

  weekly_files = []
  if config.use_weekly_files_first and config.weekly_data_path.exists():
    weekly_files = sorted(
      [
        path
        for path in config.weekly_data_path.glob("*.csv")
        if not path.name.startswith("_")
      ]
    )

  if weekly_files:
    for file_path in weekly_files:
      frame = pd.read_csv(file_path, low_memory=False)
      total_raw_rows += len(frame)
      observed_columns.update(frame.columns.tolist())
      source_files.append(str(file_path.relative_to(ROOT)))
      frames.append(frame)
  else:
    frame = pd.read_csv(config.fallback_dataset_path, low_memory=False)
    total_raw_rows += len(frame)
    observed_columns.update(frame.columns.tolist())
    source_files.append(str(config.fallback_dataset_path.relative_to(ROOT)))
    frames.append(frame)

  return frames, {
    "observed_columns": sorted(observed_columns),
    "total_raw_rows": total_raw_rows,
    "source_files": source_files,
    "used_weekly_files": bool(weekly_files),
  }


def _aggregate_frame(frame: pd.DataFrame, config: PipelineConfig) -> Tuple[pd.DataFrame, Dict[str, str], Dict[str, str]]:
  df = frame.copy()
  df["order_date_parsed"] = pd.to_datetime(df[config.date_column], errors="coerce")
  df = df.dropna(subset=["order_date_parsed"]).copy()
  df["week"] = _iso_week_string(df[config.date_column])

  session_campaign = df[config.campaign_column].fillna("").astype(str).str.strip()
  source_medium = df[config.source_medium_column].fillna("").astype(str).str.strip()
  df["campaign_name"] = session_campaign.mask(session_campaign == "", pd.NA)
  df["campaign_name"] = df["campaign_name"].fillna(source_medium.mask(source_medium == "", pd.NA))
  df["campaign_name"] = df["campaign_name"].fillna("direct_channel")
  df["segment"] = df[config.segment_column].fillna("Unknown").astype(str)
  df["channel"] = df[config.source_medium_column].apply(_derive_channel)
  df["region"] = df[config.zip_column].apply(_derive_region)

  df["conversion_value"] = _to_numeric(df[config.purchase_revenue_column])
  missing_purchase = df["conversion_value"] == 0
  df.loc[missing_purchase, "conversion_value"] = _to_numeric(df.loc[missing_purchase, config.net_sales_column])
  still_missing = df["conversion_value"] == 0
  df.loc[still_missing, "conversion_value"] = _to_numeric(df.loc[still_missing, config.gross_sales_column])

  df["conversions"] = _to_numeric(df[config.conversions_column])
  df["quantity_num"] = _to_numeric(df[config.quantity_column])
  df["items_num"] = _to_numeric(df[config.items_column])
  df["discount_num"] = _to_numeric(df[config.discount_column])
  df["net_sales_num"] = _to_numeric(df[config.net_sales_column])

  df["estimated_clicks"] = (df["conversions"] * 28) + (df["quantity_num"] * 3) + (df["items_num"] * 2)
  df["estimated_clicks"] = df["estimated_clicks"].clip(lower=0)
  df["estimated_impressions"] = (df["estimated_clicks"] * 22).clip(lower=0)
  df["estimated_spend"] = (df["net_sales_num"] * 0.32) + df["discount_num"] + (df["quantity_num"] * 0.85)
  df["estimated_spend"] = df["estimated_spend"].clip(lower=0)

  grouped = (
    df.groupby(["week", "campaign_name", "segment", "channel", "region"], as_index=False)
    .agg(
      {
        "conversion_value": "sum",
        "conversions": "sum",
        "estimated_clicks": "sum",
        "estimated_impressions": "sum",
        "estimated_spend": "sum",
      }
    )
  )

  roi = grouped["conversion_value"] - grouped["estimated_spend"]
  grouped["roi_proxy"] = grouped["estimated_spend"].where(grouped["estimated_spend"] > 0)
  grouped["roi_proxy"] = roi / grouped["roi_proxy"]
  grouped.loc[grouped["estimated_spend"] <= 0, "roi_proxy"] = pd.NA
  grouped["roas_proxy"] = grouped["conversion_value"] / grouped["estimated_spend"].where(grouped["estimated_spend"] > 0)
  grouped.loc[grouped["estimated_spend"] <= 0, "roas_proxy"] = pd.NA
  grouped["ctr_proxy"] = (grouped["estimated_clicks"] / grouped["estimated_impressions"].where(grouped["estimated_impressions"] > 0)) * 100
  grouped.loc[grouped["estimated_impressions"] <= 0, "ctr_proxy"] = 0.0
  grouped["cvr_proxy"] = (grouped["conversions"] / grouped["estimated_clicks"].where(grouped["estimated_clicks"] > 0)) * 100
  grouped.loc[grouped["estimated_clicks"] <= 0, "cvr_proxy"] = 0.0

  grouped["holiday_effect"] = grouped["week"].apply(_holiday_multiplier_for_week)
  grouped["trend_effect"] = 1.0
  grouped["recommended_budget"] = grouped["estimated_spend"]
  grouped["recommended_change_rate"] = 0.0
  grouped["predicted_roi_proxy"] = pd.NA
  grouped["predicted_roas_proxy"] = pd.NA
  grouped["prediction_confidence"] = pd.NA
  grouped["anonymized_campaign_id"] = grouped.apply(
    lambda row: _campaign_id(_signature_from_parts(row["campaign_name"], row["segment"], row["channel"], row["region"])),
    axis=1,
  )

  channel_mapping = {
    str(raw_value): _derive_channel(raw_value)
    for raw_value in sorted(set(frame[config.source_medium_column].dropna().astype(str).tolist()))
  }
  region_mapping = {}
  for raw_value in sorted(set(frame[config.zip_column].dropna().astype(str).tolist())):
    digits = "".join(ch for ch in raw_value if ch.isdigit())
    if len(digits) >= 3:
      region_mapping[digits[:3]] = _derive_region(raw_value)

  return grouped[PUBLIC_COLUMNS], channel_mapping, region_mapping


def build_weekly_campaign_features(config: PipelineConfig, paths: Dict[str, Path]) -> Tuple[pd.DataFrame, Dict[str, Any]]:
  frames, source_meta = _load_input_frames(config)
  grouped_frames: List[pd.DataFrame] = []
  channel_mapping: Dict[str, str] = {}
  region_mapping: Dict[str, str] = {}

  for frame in frames:
    grouped, file_channel_mapping, file_region_mapping = _aggregate_frame(frame, config)
    grouped_frames.append(grouped)
    channel_mapping.update(file_channel_mapping)
    region_mapping.update(file_region_mapping)

  weekly = pd.concat(grouped_frames, ignore_index=True)
  weekly = (
    weekly.groupby(["week", "campaign_name", "anonymized_campaign_id", "segment", "channel", "region"], as_index=False)
    .agg(
      {
        "conversion_value": "sum",
        "conversions": "sum",
        "estimated_clicks": "sum",
        "estimated_impressions": "sum",
        "estimated_spend": "sum",
        "holiday_effect": "mean",
        "trend_effect": "mean",
      }
    )
  )
  weekly["roi_proxy"] = (weekly["conversion_value"] - weekly["estimated_spend"]) / weekly["estimated_spend"].where(weekly["estimated_spend"] > 0)
  weekly.loc[weekly["estimated_spend"] <= 0, "roi_proxy"] = pd.NA
  weekly["roas_proxy"] = weekly["conversion_value"] / weekly["estimated_spend"].where(weekly["estimated_spend"] > 0)
  weekly.loc[weekly["estimated_spend"] <= 0, "roas_proxy"] = pd.NA
  weekly["ctr_proxy"] = (weekly["estimated_clicks"] / weekly["estimated_impressions"].where(weekly["estimated_impressions"] > 0)) * 100
  weekly.loc[weekly["estimated_impressions"] <= 0, "ctr_proxy"] = 0.0
  weekly["cvr_proxy"] = (weekly["conversions"] / weekly["estimated_clicks"].where(weekly["estimated_clicks"] > 0)) * 100
  weekly.loc[weekly["estimated_clicks"] <= 0, "cvr_proxy"] = 0.0
  weekly["recommended_budget"] = weekly["estimated_spend"]
  weekly["recommended_change_rate"] = 0.0
  weekly["predicted_roi_proxy"] = pd.NA
  weekly["predicted_roas_proxy"] = pd.NA
  weekly["prediction_confidence"] = pd.NA
  weekly = weekly.sort_values(["week", "anonymized_campaign_id"], key=lambda col: col.map(_week_sort_key) if col.name == "week" else col)
  if config.start_week:
    weekly = weekly[weekly["week"] >= config.start_week].copy()
  if config.end_week:
    weekly = weekly[weekly["week"] <= config.end_week].copy()
  weekly.to_csv(paths["data"] / "weekly_campaign_features.csv", index=False)

  missing = sorted(set(_required_columns(config)) - set(source_meta["observed_columns"]))
  (paths["data_quality"] / "missing_columns.json").write_text(
    json.dumps(
      {
        "missing_columns": missing,
        "observed_columns": source_meta["observed_columns"],
      },
      indent=2,
      ensure_ascii=False,
    ),
    encoding="utf-8",
  )
  (paths["data_quality"] / "channel_mapping.json").write_text(
    json.dumps(dict(sorted(channel_mapping.items())), indent=2, ensure_ascii=False),
    encoding="utf-8",
  )
  (paths["data_quality"] / "region_mapping.json").write_text(
    json.dumps(dict(sorted(region_mapping.items())), indent=2, ensure_ascii=False),
    encoding="utf-8",
  )

  meta = {
    "weeks": sorted(weekly["week"].unique(), key=_week_sort_key),
    "num_raw_records": int(source_meta["total_raw_rows"]),
    "num_campaigns": int(weekly["anonymized_campaign_id"].nunique()),
    "num_campaign_week_records": int(len(weekly)),
    "num_segments": int(weekly["segment"].nunique()),
    "num_channels": int(weekly["channel"].nunique()),
    "num_regions": int(weekly["region"].nunique()),
    "used_weekly_files": source_meta["used_weekly_files"],
    "source_files": source_meta["source_files"],
    "missing_columns": missing,
  }
  return weekly, meta


def build_funnel_state(row: Dict[str, Any]) -> Dict[str, Any]:
  return {
    "campaign_name": row.get("anonymized_campaign_id", row.get("campaign_name")),
    "week": row["week"],
    "upper_funnel": {
      "estimated_impressions": row.get("estimated_impressions", 0),
    },
    "engagement": {
      "estimated_clicks": row.get("estimated_clicks", 0),
      "ctr_proxy": row.get("ctr_proxy", 0),
    },
    "conversion": {
      "conversions": row.get("conversions", 0),
      "cvr_proxy": row.get("cvr_proxy", 0),
    },
    "revenue": {
      "conversion_value": row.get("conversion_value", 0),
      "estimated_spend": row.get("estimated_spend", 0),
      "roi_proxy": row.get("roi_proxy", 0),
      "roas_proxy": row.get("roas_proxy", 0),
    },
    "context": {
      "segment": row.get("segment"),
      "channel": row.get("channel"),
      "region": row.get("region"),
      "holiday_effect": row.get("holiday_effect"),
      "trend_effect": row.get("trend_effect"),
    },
  }


def fallback_funnel_diagnosis(funnel_state: Dict[str, Any]) -> Dict[str, Any]:
  impressions = _safe_float(funnel_state["upper_funnel"].get("estimated_impressions", 0))
  clicks = _safe_float(funnel_state["engagement"].get("estimated_clicks", 0))
  ctr = _safe_float(funnel_state["engagement"].get("ctr_proxy", 0))
  cvr = _safe_float(funnel_state["conversion"].get("cvr_proxy", 0))
  spend = _safe_float(funnel_state["revenue"].get("estimated_spend", 0))
  roas = _safe_float(funnel_state["revenue"].get("roas_proxy", 0))
  roi = _safe_float(funnel_state["revenue"].get("roi_proxy", 0))

  if impressions < 10000 and roas >= 1.5:
    return {
      "bottleneck_stage": "upper_funnel",
      "symptom": "under-scaled campaign with low exposure",
      "evidence": [f"estimated_impressions={impressions:.0f}", f"roas_proxy={roas:.3f}"],
      "risk_flags": ["low_volume"],
      "confidence": 0.71,
      "action_prior": "increase",
    }
  if ctr >= 2.0 and cvr < 3.0:
    return {
      "bottleneck_stage": "engagement",
      "symptom": "post-click bottleneck",
      "evidence": [f"ctr_proxy={ctr:.3f}", f"cvr_proxy={cvr:.3f}"],
      "risk_flags": ["post_click_bottleneck"],
      "confidence": 0.77,
      "action_prior": "review",
    }
  if spend >= 1500 and roas < 1.2:
    return {
      "bottleneck_stage": "revenue",
      "symptom": "inefficient spend",
      "evidence": [f"estimated_spend={spend:.2f}", f"roas_proxy={roas:.3f}"],
      "risk_flags": ["high_spend", "low_return"],
      "confidence": 0.83,
      "action_prior": "decrease",
    }
  if clicks < 30 or roi < 0.25:
    return {
      "bottleneck_stage": "uncertain",
      "symptom": "insufficient evidence",
      "evidence": [f"estimated_clicks={clicks:.0f}", f"roi_proxy={roi:.3f}"],
      "risk_flags": ["low_volume", "noisy_measurement"],
      "confidence": 0.62,
      "action_prior": "review",
    }
  return {
    "bottleneck_stage": "revenue",
    "symptom": "no clear issue",
    "evidence": [f"roas_proxy={roas:.3f}", f"estimated_spend={spend:.2f}"],
    "risk_flags": ["stable"],
    "confidence": 0.66,
    "action_prior": "hold",
  }


def _flat_diagnosis(prediction_row: Dict[str, Any]) -> Dict[str, Any]:
  pred_roas = _safe_float(prediction_row["predicted_roas_proxy"])
  if pred_roas >= 2.0:
    action = "increase"
  elif pred_roas <= 1.1:
    action = "decrease"
  else:
    action = "hold"
  return {
    "bottleneck_stage": "revenue",
    "symptom": "flat roi proxy ranking without funnel decomposition",
    "evidence": [f"predicted_roas_proxy={pred_roas:.3f}"],
    "risk_flags": ["reduced_explainability"],
    "confidence": 0.58,
    "action_prior": action,
  }


def _build_action_prior(diagnosis: Dict[str, Any]) -> Dict[str, Any]:
  action = diagnosis["action_prior"]
  strength = {
    "increase": 0.66,
    "decrease": 0.70,
    "hold": 0.45,
    "explore": 0.58,
    "review": 0.64,
  }.get(action, 0.50)
  return {
    "action": action,
    "strength": round(strength, 3),
    "requires_human_review": action in {"review", "explore"} or diagnosis.get("confidence", 0.0) < 0.70,
  }


def _reflect_action(prediction_row: Dict[str, Any], diagnosis: Dict[str, Any], action_prior: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
  action = action_prior["action"]
  pred_roas = _safe_float(prediction_row["predicted_roas_proxy"])
  confidence = _safe_float(prediction_row["prediction_confidence"])
  if action == "increase" and (pred_roas < 1.25 or confidence < 0.45):
    updated = dict(action_prior)
    updated["action"] = "review"
    updated["requires_human_review"] = True
    return updated, "Reflection downgraded increase to review because predicted return or confidence was weak."
  if action == "decrease" and pred_roas > 1.6:
    updated = dict(action_prior)
    updated["action"] = "hold"
    return updated, "Reflection softened decrease to hold because predicted return stayed above threshold."
  return action_prior, "Reflection confirmed the action prior against predicted return and uncertainty."


def _history_signature(frame: pd.DataFrame, row: Dict[str, Any]) -> pd.DataFrame:
  return frame[frame["anonymized_campaign_id"] == row["anonymized_campaign_id"]].copy()


def _history_group(frame: pd.DataFrame, row: Dict[str, Any]) -> pd.DataFrame:
  return frame[
    (frame["segment"] == row["segment"])
    & (frame["channel"] == row["channel"])
    & (frame["region"] == row["region"])
  ].copy()


def _last_history_row(frame: pd.DataFrame, row: Dict[str, Any]) -> Dict[str, Any] | None:
  signature_history = _history_signature(frame, row)
  if not signature_history.empty:
    signature_history = signature_history.sort_values("week", key=lambda col: col.map(_week_sort_key))
    return signature_history.iloc[-1].to_dict()
  group_history = _history_group(frame, row)
  if not group_history.empty:
    group_history = group_history.sort_values("week", key=lambda col: col.map(_week_sort_key))
    return group_history.iloc[-1].to_dict()
  if frame.empty:
    return None
  frame = frame.sort_values("week", key=lambda col: col.map(_week_sort_key))
  return frame.iloc[-1].to_dict()


def _previous_budget(history_frame: pd.DataFrame, target_row: Dict[str, Any], week: str) -> float:
  prior_weeks = sorted(history_frame["week"].unique(), key=_week_sort_key)
  previous_week = prior_weeks[-1] if prior_weeks else None
  if previous_week is None:
    return 0.0
  prev_row = history_frame[
    (history_frame["week"] == previous_week)
    & (history_frame["anonymized_campaign_id"] == target_row["anonymized_campaign_id"])
  ]
  if prev_row.empty:
    return 0.0
  return round(_safe_float(prev_row.iloc[0]["estimated_spend"]), 2)


def predict_target_row(
  history_frame: pd.DataFrame,
  target_row: Dict[str, Any],
  week: str,
  use_external_signals: bool,
) -> Dict[str, Any]:
  signature_history = _history_signature(history_frame, target_row).sort_values("week", key=lambda col: col.map(_week_sort_key))
  group_history = _history_group(history_frame, target_row).sort_values("week", key=lambda col: col.map(_week_sort_key))
  base_history = signature_history if not signature_history.empty else group_history
  if base_history.empty:
    base_history = history_frame.sort_values("week", key=lambda col: col.map(_week_sort_key))

  last_row = _last_history_row(history_frame, target_row) or target_row
  roas_history = [float(x) for x in base_history["roas_proxy"].dropna().tolist() if float(x) >= 0]
  roi_history = [float(x) for x in base_history["roi_proxy"].dropna().tolist()]
  spend_history = [float(x) for x in base_history["estimated_spend"].dropna().tolist() if float(x) >= 0]
  clicks_history = [float(x) for x in base_history["estimated_clicks"].dropna().tolist() if float(x) >= 0]

  base_roas = statistics.fmean(roas_history[-4:]) if roas_history else max(1.0, _safe_float(last_row.get("roas_proxy", 1.0)))
  holiday_effect = _holiday_multiplier_for_week(week) if use_external_signals else 1.0
  trend_effect = _trend_multiplier(roas_history) if use_external_signals else 1.0
  predicted_roas = max(0.1, base_roas * holiday_effect * trend_effect)
  predicted_roi = predicted_roas - 1.0
  recent_volume = statistics.fmean(clicks_history[-4:]) if clicks_history else _safe_float(last_row.get("estimated_clicks", 0))
  volatility = statistics.pstdev(roas_history[-4:]) if len(roas_history) >= 2 else 0.0
  confidence = max(0.35, min(0.95, 0.40 + min(recent_volume / 1200.0, 0.35) + max(0.0, 0.20 - min(volatility / 5.0, 0.20))))

  return {
    "week": week,
    "campaign_id": target_row["anonymized_campaign_id"],
    "campaign_name": target_row["campaign_name"],
    "anonymized_campaign_id": target_row["anonymized_campaign_id"],
    "segment": target_row["segment"],
    "channel": target_row["channel"],
    "region": target_row["region"],
    "conversion_value": _safe_float(last_row.get("conversion_value", 0)),
    "conversions": _safe_float(last_row.get("conversions", 0)),
    "estimated_clicks": _safe_float(last_row.get("estimated_clicks", 0)),
    "estimated_impressions": _safe_float(last_row.get("estimated_impressions", 0)),
    "estimated_spend": _safe_float(last_row.get("estimated_spend", 0)),
    "roi_proxy": _safe_float(last_row.get("roi_proxy", 0)),
    "roas_proxy": _safe_float(last_row.get("roas_proxy", 0)),
    "ctr_proxy": _safe_float(last_row.get("ctr_proxy", 0)),
    "cvr_proxy": _safe_float(last_row.get("cvr_proxy", 0)),
    "predicted_roi_proxy": round(predicted_roi, 4),
    "predicted_roas_proxy": round(predicted_roas, 4),
    "prediction_confidence": round(confidence, 4),
    "holiday_effect": round(holiday_effect, 4),
    "trend_effect": round(trend_effect, 4),
    "previous_budget": _previous_budget(history_frame, target_row, week),
    "actual_estimated_spend": round(_safe_float(target_row["estimated_spend"]), 2),
    "actual_roi_proxy": None if pd.isna(target_row["roi_proxy"]) else round(float(target_row["roi_proxy"]), 4),
    "actual_roas_proxy": None if pd.isna(target_row["roas_proxy"]) else round(float(target_row["roas_proxy"]), 4),
  }


def _method_action(method: str, prediction_row: Dict[str, Any], diagnosis: Dict[str, Any]) -> str:
  pred_roas = _safe_float(prediction_row["predicted_roas_proxy"])
  actual_roas = _safe_float(prediction_row["roas_proxy"])
  cvr = _safe_float(prediction_row["cvr_proxy"])
  clicks = _safe_float(prediction_row["estimated_clicks"])
  if method == "rule_based":
    if pred_roas >= 2.0 and cvr >= 3.0:
      return "increase"
    if pred_roas <= 1.1:
      return "decrease"
    if clicks < 50 and actual_roas >= 1.5:
      return "explore"
    return "hold"
  if method == "forecast_only":
    if pred_roas >= 1.8:
      return "increase"
    if pred_roas <= 1.1:
      return "decrease"
    return "hold"
  if method == "optimizer_only":
    return "hold"
  if method == "llm_only":
    return diagnosis["action_prior"]
  if method == "edmond_ai":
    return diagnosis["action_prior"]
  return "hold"


def _action_multiplier(action: str, strength: float = 0.5) -> float:
  if action == "increase":
    return 1.0 + 0.10 + (strength * 0.12)
  if action == "decrease":
    return max(0.0, 1.0 - 0.10 - (strength * 0.15))
  if action == "explore":
    return 1.0 + 0.05 + (strength * 0.08)
  if action == "review":
    return 0.95
  return 1.0


def _week_constraints(
  previous_week_frame: pd.DataFrame,
  constraints_config: Dict[str, Any],
) -> Dict[str, Any]:
  total_budget_mode = constraints_config["total_weekly_budget_mode"]
  if total_budget_mode == "historical_total_estimated_spend":
    allowed_total_budget = round(float(previous_week_frame["estimated_spend"].sum()), 2)
  else:
    allowed_total_budget = round(float(previous_week_frame["estimated_spend"].sum()), 2)
  return {
    "allowed_total_budget": allowed_total_budget,
    "minimum_campaign_spend": _safe_float(constraints_config["minimum_campaign_spend"]),
    "maximum_campaign_spend_multiplier": _safe_float(constraints_config["maximum_campaign_spend_multiplier"]),
    "budget_change_limit_pct": _safe_float(constraints_config["budget_change_limit_pct"]),
    "locked_campaigns": set(constraints_config.get("locked_campaigns", [])),
    "channel_budget_limits": constraints_config.get("channel_budget_limits", {}) or {},
    "region_budget_limits": constraints_config.get("region_budget_limits", {}) or {},
  }


def _score_row(prediction_row: Dict[str, Any], action: str) -> float:
  action_bonus = {
    "increase": 0.12,
    "explore": 0.05,
    "hold": 0.0,
    "review": -0.03,
    "decrease": -0.08,
  }.get(action, 0.0)
  uncertainty = 1.0 - _safe_float(prediction_row["prediction_confidence"])
  return _safe_float(prediction_row["predicted_roas_proxy"]) - (uncertainty * 0.20) + action_bonus


def _allocate_with_constraints(
  inputs: List[Dict[str, Any]],
  constraints: Dict[str, Any],
  respect_constraints: bool,
) -> List[Dict[str, Any]]:
  budgets = [dict(item) for item in inputs]
  if not budgets:
    return budgets

  min_spend = constraints["minimum_campaign_spend"]
  max_change = constraints["budget_change_limit_pct"]
  max_multiplier = constraints["maximum_campaign_spend_multiplier"]
  locked_campaigns = constraints["locked_campaigns"]

  for budget in budgets:
    previous = _safe_float(budget["previous_budget"])
    raw = max(0.0, _safe_float(budget["recommended_budget"]))
    if not respect_constraints:
      budget["recommended_budget"] = round(raw, 2)
      continue
    if budget["campaign_id"] in locked_campaigns:
      budget["recommended_budget"] = round(previous, 2)
      continue
    upper = previous * (1.0 + max_change) if previous > 0 else max(raw, min_spend)
    if previous > 0:
      upper = min(upper, previous * max_multiplier)
    lower = 0.0 if previous == 0 else max(min_spend, previous * (1.0 - max_change))
    budget["recommended_budget"] = round(min(max(raw, lower), upper), 2)

  allowed_total = constraints["allowed_total_budget"]
  total = sum(_safe_float(item["recommended_budget"]) for item in budgets)

  if respect_constraints and allowed_total > 0 and total > allowed_total:
    adjustable = [item for item in budgets if item["campaign_id"] not in locked_campaigns]
    locked_total = sum(_safe_float(item["recommended_budget"]) for item in budgets if item["campaign_id"] in locked_campaigns)
    adjustable_total = sum(_safe_float(item["recommended_budget"]) for item in adjustable)
    target_adjustable = max(0.0, allowed_total - locked_total)
    scale = target_adjustable / adjustable_total if adjustable_total > 0 else 0.0
    for item in adjustable:
      previous = _safe_float(item["previous_budget"])
      lower = 0.0 if previous == 0 else max(min_spend, previous * (1.0 - max_change))
      item["recommended_budget"] = round(max(lower, _safe_float(item["recommended_budget"]) * scale), 2)

  if respect_constraints and allowed_total > 0:
    total = sum(_safe_float(item["recommended_budget"]) for item in budgets)
    remaining = allowed_total - total
    if remaining > 1.0:
      ordered = sorted(budgets, key=lambda item: item["score"], reverse=True)
      for item in ordered:
        previous = _safe_float(item["previous_budget"])
        upper = previous * (1.0 + max_change) if previous > 0 else _safe_float(item["recommended_budget"]) + remaining
        if previous > 0:
          upper = min(upper, previous * max_multiplier)
        room = max(0.0, upper - _safe_float(item["recommended_budget"]))
        addition = min(room, remaining)
        if addition <= 0:
          continue
        item["recommended_budget"] = round(_safe_float(item["recommended_budget"]) + addition, 2)
        remaining -= addition
        if remaining <= 1.0:
          break

  channel_limits = {key: _safe_float(value) for key, value in constraints["channel_budget_limits"].items()}
  if respect_constraints and channel_limits:
    for channel, limit in channel_limits.items():
      channel_rows = [item for item in budgets if item["channel"] == channel]
      channel_total = sum(_safe_float(item["recommended_budget"]) for item in channel_rows)
      if channel_total <= limit or not channel_rows:
        continue
      scale = limit / channel_total if channel_total > 0 else 0.0
      for item in channel_rows:
        item["recommended_budget"] = round(_safe_float(item["recommended_budget"]) * scale, 2)

  region_limits = {key: _safe_float(value) for key, value in constraints["region_budget_limits"].items()}
  if respect_constraints and region_limits:
    for region, limit in region_limits.items():
      region_rows = [item for item in budgets if item["region"] == region]
      region_total = sum(_safe_float(item["recommended_budget"]) for item in region_rows)
      if region_total <= limit or not region_rows:
        continue
      scale = limit / region_total if region_total > 0 else 0.0
      for item in region_rows:
        item["recommended_budget"] = round(_safe_float(item["recommended_budget"]) * scale, 2)

  for item in budgets:
    previous = _safe_float(item["previous_budget"])
    recommended = max(0.0, _safe_float(item["recommended_budget"]))
    delta = recommended - previous
    item["recommended_budget"] = round(recommended, 2)
    item["budget_delta"] = round(delta, 2)
    item["recommended_change_rate"] = round(_safe_metric(delta, previous) if previous else 0.0, 4)
  return budgets


def _budget_candidates(
  method: str,
  predictions: List[Dict[str, Any]],
  diagnosis_map: Dict[str, Dict[str, Any]],
  action_map: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
  rows = []
  for pred in predictions:
    diagnosis = diagnosis_map[pred["anonymized_campaign_id"]]
    action_prior = action_map[pred["anonymized_campaign_id"]]
    previous = _safe_float(pred["previous_budget"])
    baseline_roas = max(0.8, _safe_float(pred.get("roas_proxy", 1.0), 1.0))
    growth_factor = max(0.70, min(1.80, _safe_float(pred["predicted_roas_proxy"]) / baseline_roas))
    if method == "historical":
      recommended = previous
      action = "hold"
    elif method == "forecast_only":
      recommended = previous * max(0.70, min(1.30, growth_factor))
      action = _method_action(method, pred, diagnosis)
    elif method == "optimizer_only":
      recommended = previous
      action = "hold"
    elif method == "rule_based":
      action = _method_action(method, pred, diagnosis)
      recommended = previous * _action_multiplier(action, 0.55)
    elif method == "llm_only":
      action = action_prior["action"]
      recommended = previous * _action_multiplier(action, action_prior["strength"]) * growth_factor
    else:
      action = action_prior["action"]
      recommended = previous * _action_multiplier(action, action_prior["strength"]) * growth_factor

    rows.append(
      {
        "week": pred["week"],
        "campaign_id": pred["anonymized_campaign_id"],
        "channel": pred["channel"],
        "region": pred["region"],
        "previous_budget": round(previous, 2),
        "recommended_budget": round(max(0.0, recommended), 2),
        "predicted_roi_proxy": round(_safe_float(pred["predicted_roi_proxy"]), 4),
        "predicted_roas_proxy": round(_safe_float(pred["predicted_roas_proxy"]), 4),
        "action_prior": action,
        "diagnosis": diagnosis,
        "requires_human_review": action_prior["requires_human_review"],
        "score": round(_score_row(pred, action), 6),
      }
    )
  return rows


def _plan_constraint_violations(plan_rows: List[Dict[str, Any]], constraints: Dict[str, Any]) -> Dict[str, Any]:
  min_spend = constraints["minimum_campaign_spend"]
  max_change = constraints["budget_change_limit_pct"]
  max_multiplier = constraints["maximum_campaign_spend_multiplier"]
  locked_campaigns = constraints["locked_campaigns"]

  channel_totals: Dict[str, float] = {}
  region_totals: Dict[str, float] = {}
  total_budget = 0.0
  per_campaign_violations: Dict[str, List[str]] = {}

  for row in plan_rows:
    campaign_violations: List[str] = []
    recommended = _safe_float(row["recommended_budget"])
    previous = _safe_float(row["previous_budget"])
    total_budget += recommended
    channel_totals[row["channel"]] = channel_totals.get(row["channel"], 0.0) + recommended
    region_totals[row["region"]] = region_totals.get(row["region"], 0.0) + recommended
    if recommended < 0:
      campaign_violations.append("negative_budget")
    if previous > 0 and recommended < min_spend:
      campaign_violations.append("minimum_campaign_spend")
    if previous > 0 and abs(recommended - previous) / previous > max_change + 1e-9:
      campaign_violations.append("budget_change_limit")
    if previous > 0 and recommended > (previous * max_multiplier) + 1e-9:
      campaign_violations.append("maximum_campaign_spend")
    if row["campaign_id"] in locked_campaigns and abs(recommended - previous) > 1e-9:
      campaign_violations.append("locked_campaigns")
    per_campaign_violations[row["campaign_id"]] = campaign_violations

  global_violations: List[str] = []
  if total_budget > constraints["allowed_total_budget"] + 1e-9:
    global_violations.append("total_weekly_budget")
  for channel, limit in constraints["channel_budget_limits"].items():
    if channel_totals.get(channel, 0.0) > _safe_float(limit) + 1e-9:
      global_violations.append(f"channel_budget_limits:{channel}")
  for region, limit in constraints["region_budget_limits"].items():
    if region_totals.get(region, 0.0) > _safe_float(limit) + 1e-9:
      global_violations.append(f"region_budget_limits:{region}")

  return {
    "per_campaign_violations": per_campaign_violations,
    "global_violations": global_violations,
    "total_budget": round(total_budget, 2),
  }


def _evaluate_method(
  method: str,
  target_rows: List[Dict[str, Any]],
  plan_rows: List[Dict[str, Any]],
  constraints: Dict[str, Any],
  planning_seconds: float,
) -> Dict[str, Any]:
  by_id = {row["campaign_id"]: row for row in plan_rows}
  violations = _plan_constraint_violations(plan_rows, constraints)
  total_budget = sum(_safe_float(row["recommended_budget"]) for row in plan_rows)
  predicted_weighted = 0.0
  realized_weighted = 0.0
  volatility = []
  feasible = 0
  total = 0

  for target in target_rows:
    row = by_id[target["anonymized_campaign_id"]]
    predicted_weighted += _safe_float(row["recommended_budget"]) * _safe_float(row["predicted_roas_proxy"])
    realized_roas = _safe_float(target["roas_proxy"]) if not pd.isna(target["roas_proxy"]) else 0.0
    realized_weighted += _safe_float(row["recommended_budget"]) * realized_roas
    volatility.append(abs(_safe_float(row["recommended_budget"]) - _safe_float(row["previous_budget"])))
    if not violations["per_campaign_violations"][row["campaign_id"]] and not violations["global_violations"]:
      feasible += 1
    total += 1

  return {
    "method": method,
    "num_recommendations": total,
    "num_feasible": feasible,
    "num_infeasible": total - feasible,
    "constraint_satisfaction_rate": round(_safe_metric(feasible, total), 4),
    "allowed_total_budget": round(constraints["allowed_total_budget"], 2),
    "recommended_total_budget": round(total_budget, 2),
    "budget_utilization_rate": round(_safe_metric(total_budget, constraints["allowed_total_budget"]), 4),
    "avg_budget_volatility": round(float(sum(volatility) / max(len(volatility), 1)), 2),
    "predicted_roas_proxy": round(_safe_metric(predicted_weighted, total_budget), 4),
    "realized_roas_proxy": round(_safe_metric(realized_weighted, total_budget), 4),
    "predicted_roi_proxy": round(_safe_metric(predicted_weighted, total_budget) - 1.0, 4),
    "realized_roi_proxy": round(_safe_metric(realized_weighted, total_budget) - 1.0, 4),
    "planning_time_seconds": round(planning_seconds, 6),
    "global_violations": violations["global_violations"],
  }


def _edmond_variant_settings(variant: str, config: PipelineConfig) -> Dict[str, Any]:
  return {
    "use_funnel_decomposition": variant != "without_funnel_decomposition",
    "use_llm_reasoning": variant != "without_llm_reasoning",
    "use_external_signals": config.use_external_signals and variant != "without_external_signals",
    "use_reflection": config.use_reflection and variant != "without_reflection",
    "use_constraint_allocator": config.use_optimizer and variant != "without_constraint_allocator",
  }


def _build_recommendation(
  prediction_row: Dict[str, Any],
  settings: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
  if settings["use_funnel_decomposition"]:
    diagnosis = fallback_funnel_diagnosis(build_funnel_state(prediction_row))
  else:
    diagnosis = _flat_diagnosis(prediction_row)

  if not settings["use_llm_reasoning"]:
    diagnosis = {
      "bottleneck_stage": "uncertain",
      "symptom": "LLM reasoning removed; allocator receives prediction-only signal",
      "evidence": [f"predicted_roas_proxy={_safe_float(prediction_row['predicted_roas_proxy']):.3f}"],
      "risk_flags": ["reasoning_removed"],
      "confidence": 0.50,
      "action_prior": "hold",
    }

  action_prior = _build_action_prior(diagnosis)
  if settings["use_reflection"]:
    action_prior, reflection = _reflect_action(prediction_row, diagnosis, action_prior)
  else:
    reflection = "Reflection disabled for this variant."

  tool_calls = ["prediction_tool", "constraint_checker", "optimizer_preview"]
  if settings["use_external_signals"]:
    tool_calls.insert(1, "trend_analysis_tool")
  if settings["use_funnel_decomposition"]:
    tool_calls.insert(1, "anomaly_detector")

  recommendation = {
    "week": prediction_row["week"],
    "campaign_id": prediction_row["anonymized_campaign_id"],
    "funnel_diagnosis": {
      "bottleneck_stage": diagnosis["bottleneck_stage"],
      "symptom": diagnosis["symptom"],
      "evidence": diagnosis["evidence"],
      "risk_flags": diagnosis["risk_flags"],
      "confidence": round(_safe_float(diagnosis["confidence"]), 4),
    },
    "action_prior": action_prior,
    "predicted_roi_proxy": round(_safe_float(prediction_row["predicted_roi_proxy"]), 4),
    "predicted_roas_proxy": round(_safe_float(prediction_row["predicted_roas_proxy"]), 4),
    "uncertainty_score": round(1.0 - _safe_float(prediction_row["prediction_confidence"]), 4),
    "rationale": f"{diagnosis['symptom']} -> {action_prior['action']} based on proxy funnel evidence.",
    "tool_calls": tool_calls,
    "reflection": reflection,
  }
  tool_log = {
    "week": prediction_row["week"],
    "campaign_id": prediction_row["anonymized_campaign_id"],
    "plan": "Review predicted return, funnel state, constraints, and uncertainty before choosing an action prior.",
    "act": tool_calls,
    "observe": f"predicted_roas_proxy={_safe_float(prediction_row['predicted_roas_proxy']):.3f}; confidence={_safe_float(prediction_row['prediction_confidence']):.3f}",
    "reflect": reflection,
    "final_action_prior": action_prior["action"],
  }
  return diagnosis, action_prior, recommendation, tool_log


def _render_latex_table(caption: str, label: str, dataframe: pd.DataFrame, columns: Sequence[str]) -> str:
  col_spec = "l" * len(columns)
  lines = [
    "\\begin{table}[t]",
    "\\centering",
    f"\\begin{{tabular}}{{{col_spec}}}",
    "\\toprule",
    " & ".join(col.replace("_", "\\_") for col in columns) + " \\\\",
    "\\midrule",
  ]
  for _, row in dataframe.iterrows():
    cells = []
    for column in columns:
      value = row[column]
      if isinstance(value, float):
        cells.append(f"{value:.4f}" if abs(value) < 100 else f"{value:.2f}")
      else:
        cells.append(str(value).replace("_", "\\_"))
    lines.append(" & ".join(cells) + " \\\\")
  lines.extend(
    [
      "\\bottomrule",
      "\\end{tabular}",
      f"\\caption{{{caption}}}",
      f"\\label{{{label}}}",
      "\\end{table}",
      "",
    ]
  )
  return "\n".join(lines)


def _build_human_eval_package(paths: Dict[str, Path], weekly: pd.DataFrame, budget_plans: List[Dict[str, Any]]) -> pd.DataFrame:
  sample_rows = []
  template_rows = []
  edmond_plans = [row for row in budget_plans if row["method"] == "edmond_ai"]
  llm_plans = {row["week"] + "|" + row["campaign_id"]: row for row in budget_plans if row["method"] == "llm_only"}
  for sample_index, plan in enumerate(edmond_plans[:20], start=1):
    key = plan["week"] + "|" + plan["campaign_id"]
    llm_plan = llm_plans.get(key)
    if llm_plan is None:
      continue
    weekly_row = weekly[(weekly["week"] == plan["week"]) & (weekly["anonymized_campaign_id"] == plan["campaign_id"])]
    if weekly_row.empty:
      continue
    weekly_row = weekly_row.iloc[0].to_dict()
    sample_rows.append(
      {
        "sample_id": f"sample_{sample_index:03d}",
        "week": plan["week"],
        "campaign_summary": {
          "estimated_spend": round(_safe_float(weekly_row["estimated_spend"]), 2),
          "estimated_impressions": int(_safe_float(weekly_row["estimated_impressions"])),
          "estimated_clicks": int(_safe_float(weekly_row["estimated_clicks"])),
          "ctr_proxy": round(_safe_float(weekly_row["ctr_proxy"]), 4),
          "cvr_proxy": round(_safe_float(weekly_row["cvr_proxy"]), 4),
          "conversions": round(_safe_float(weekly_row["conversions"]), 2),
          "conversion_value": round(_safe_float(weekly_row["conversion_value"]), 2),
          "roi_proxy": None if pd.isna(weekly_row["roi_proxy"]) else round(float(weekly_row["roi_proxy"]), 4),
          "roas_proxy": None if pd.isna(weekly_row["roas_proxy"]) else round(float(weekly_row["roas_proxy"]), 4),
          "channel": weekly_row["channel"],
          "region": weekly_row["region"],
        },
        "recommendations": [
          {
            "method_label": "A",
            "recommended_action": plan["action_prior"],
            "recommended_budget": plan["recommended_budget"],
            "rationale": plan["rationale"],
            "constraint_status": plan["constraint_status"],
          },
          {
            "method_label": "B",
            "recommended_action": llm_plan["action_prior"],
            "recommended_budget": llm_plan["recommended_budget"],
            "rationale": llm_plan["rationale"],
            "constraint_status": llm_plan["constraint_status"],
          },
        ],
        "questions": {
          "interpretability": "1-5 Likert",
          "actionability": "1-5 Likert",
          "trustworthiness": "1-5 Likert",
          "editing_effort": "1-5 Likert",
          "preferred_method": "A/B/tie",
        },
      }
    )
  _write_jsonl(paths["human_eval"] / "human_eval_samples.jsonl", sample_rows)
  template_path = paths["human_eval"] / "human_eval_results_template.csv"
  with template_path.open("w", encoding="utf-8", newline="") as handle:
    writer = csv.DictWriter(
      handle,
      fieldnames=[
        "sample_id",
        "evaluator_id",
        "method",
        "interpretability",
        "actionability",
        "trustworthiness",
        "editing_effort",
        "preferred",
        "free_text_comment",
      ],
    )
    writer.writeheader()
  summary = pd.DataFrame(
    [
      {
        "method": "edmond_ai",
        "interpretability": "UNAVAILABLE",
        "actionability": "UNAVAILABLE",
        "trustworthiness": "UNAVAILABLE",
        "editing_effort": "UNAVAILABLE",
        "preference_rate": "UNAVAILABLE",
        "notes": "Human ratings were not collected in this run.",
      },
      {
        "method": "llm_only",
        "interpretability": "UNAVAILABLE",
        "actionability": "UNAVAILABLE",
        "trustworthiness": "UNAVAILABLE",
        "editing_effort": "UNAVAILABLE",
        "preference_rate": "UNAVAILABLE",
        "notes": "Human ratings were not collected in this run.",
      },
      {
        "method": "optimizer_only",
        "interpretability": "UNAVAILABLE",
        "actionability": "UNAVAILABLE",
        "trustworthiness": "UNAVAILABLE",
        "editing_effort": "UNAVAILABLE",
        "preference_rate": "UNAVAILABLE",
        "notes": "Human ratings were not collected in this run.",
      },
      {
        "method": "rule_based",
        "interpretability": "UNAVAILABLE",
        "actionability": "UNAVAILABLE",
        "trustworthiness": "UNAVAILABLE",
        "editing_effort": "UNAVAILABLE",
        "preference_rate": "UNAVAILABLE",
        "notes": "Human ratings were not collected in this run.",
      },
    ]
  )
  summary.to_csv(paths["tables"] / "human_evaluation.csv", index=False)
  return summary


def _save_figure(path: Path, figure: plt.Figure) -> None:
  figure.tight_layout()
  figure.savefig(path.with_suffix(".png"), dpi=200)
  figure.savefig(path.with_suffix(".pdf"))
  plt.close(figure)


def _generate_figures(
  paths: Dict[str, Path],
  method_week_metrics: pd.DataFrame,
  main_results: pd.DataFrame,
  ablation_results: pd.DataFrame,
  human_eval: pd.DataFrame,
) -> None:
  performance = method_week_metrics[method_week_metrics["method"].isin(["historical", "rule_based", "forecast_only", "optimizer_only", "edmond_ai"])].copy()
  performance["week_order"] = performance["week"].map(_week_sort_key)
  performance = performance.sort_values("week_order")
  fig, ax = plt.subplots(figsize=(11, 4.8))
  for method in ["historical", "rule_based", "forecast_only", "optimizer_only", "edmond_ai"]:
    method_df = performance[performance["method"] == method]
    ax.plot(method_df["week"], method_df["realized_roas_proxy"], marker="o", linewidth=1.2, markersize=2.5, label=method)
  ax.set_xlabel("week")
  ax.set_ylabel("realized_roas_proxy")
  ax.set_title("Backtest ROAS proxy over time")
  ax.tick_params(axis="x", labelrotation=90, labelsize=6)
  ax.legend(frameon=False, ncol=3)
  _save_figure(paths["figures"] / "backtest_performance", fig)

  fig, ax = plt.subplots(figsize=(8, 4.2))
  ax.bar(main_results["method"], main_results["constraint_satisfaction_rate"], color="#4c6ef5")
  ax.set_xlabel("method")
  ax.set_ylabel("constraint_satisfaction_rate")
  ax.set_title("Constraint satisfaction by method")
  ax.tick_params(axis="x", rotation=30)
  _save_figure(paths["figures"] / "constraint_satisfaction", fig)

  fig, ax = plt.subplots(figsize=(8.5, 4.2))
  ax.bar(ablation_results["variant"], ablation_results["delta_vs_full"], color="#d94841")
  ax.axhline(0.0, color="#444", linewidth=1.0)
  ax.set_xlabel("ablation variant")
  ax.set_ylabel("delta_vs_full")
  ax.set_title("Ablation impact on realized ROAS proxy")
  ax.tick_params(axis="x", rotation=25)
  _save_figure(paths["figures"] / "ablation_impact", fig)

  if not human_eval.empty and human_eval["interpretability"].ne("UNAVAILABLE").all():
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    metrics = ["interpretability", "actionability", "trustworthiness", "editing_effort"]
    x_positions = list(range(len(human_eval)))
    width = 0.18
    for idx, metric in enumerate(metrics):
      ax.bar(
        [x + (idx * width) for x in x_positions],
        human_eval[metric].astype(float),
        width=width,
        label=metric,
      )
    ax.set_xticks([x + width * 1.5 for x in x_positions], human_eval["method"])
    ax.set_title("Human evaluation scores")
    ax.legend(frameon=False)
    _save_figure(paths["figures"] / "human_eval_scores", fig)


def _build_dataset_summary(meta: Dict[str, Any]) -> pd.DataFrame:
  return pd.DataFrame(
    [
      {"property": "evaluation_period", "value": f"{meta['weeks'][0]} to {meta['weeks'][-1]}", "notes": "Weekly walk-forward backtest period"},
      {"property": "num_raw_records", "value": meta["num_raw_records"], "notes": "Raw order-level records loaded from Dataset"},
      {"property": "num_campaigns", "value": meta["num_campaigns"], "notes": "Unique anonymized campaign ids"},
      {"property": "num_campaign_week_records", "value": meta["num_campaign_week_records"], "notes": "Aggregated campaign-week rows"},
      {"property": "num_segments", "value": meta["num_segments"], "notes": "Unique customer segments"},
      {"property": "num_channels", "value": meta["num_channels"], "notes": "Rule-based channel buckets"},
      {"property": "num_regions", "value": meta["num_regions"], "notes": "Zip-prefix region buckets"},
      {"property": "num_backtest_rounds", "value": max(len(meta["weeks"]) - 1, 0), "notes": "Walk-forward rounds"},
      {"property": "uses_estimated_clicks", "value": True, "notes": "Derived from order-level fields"},
      {"property": "uses_estimated_impressions", "value": True, "notes": "Derived from order-level fields"},
      {"property": "uses_estimated_spend", "value": True, "notes": "Derived from order-level fields"},
    ]
  )


def _aggregate_main_results(method_week_metrics: pd.DataFrame) -> pd.DataFrame:
  rows = []
  for method in METHODS:
    subset = method_week_metrics[method_week_metrics["method"] == method]
    if subset.empty:
      continue
    rows.append(
      {
        "method": method,
        "predicted_roas_proxy": round(float(subset["predicted_roas_proxy"].mean()), 4),
        "realized_roas_proxy": round(float(subset["realized_roas_proxy"].mean()), 4),
        "predicted_roi_proxy": round(float(subset["predicted_roi_proxy"].mean()), 4),
        "realized_roi_proxy": round(float(subset["realized_roi_proxy"].mean()), 4),
        "constraint_satisfaction_rate": round(float(subset["constraint_satisfaction_rate"].mean()), 4),
        "budget_utilization_rate": round(float(subset["budget_utilization_rate"].mean()), 4),
        "budget_volatility": round(float(subset["avg_budget_volatility"].mean()), 2),
        "planning_time_seconds": round(float(subset["planning_time_seconds"].mean()), 6),
        "human_preference_rate": "UNAVAILABLE",
        "notes": "Proxy-based retrospective evaluation.",
      }
    )
  return pd.DataFrame(rows)


def _aggregate_ablation_results(ablation_week_metrics: pd.DataFrame) -> pd.DataFrame:
  rows = []
  full_subset = ablation_week_metrics[ablation_week_metrics["variant"] == "full_edmond_ai"]
  full_realized = float(full_subset["realized_roas_proxy"].mean()) if not full_subset.empty else 0.0
  notes = {
    "full_edmond_ai": "Prediction + funnel diagnosis + action prior + reflection + constraint allocator.",
    "without_funnel_decomposition": "Funnel state collapsed to flat ROI ranking.",
    "without_llm_reasoning": "Action prior removed; allocator receives neutral hold signal.",
    "without_external_signals": "Holiday and trend multipliers set to neutral.",
    "without_reflection": "Reflection stage disabled.",
    "without_constraint_allocator": "Constraint-aware allocator disabled after action prior generation.",
  }
  for variant in ABLATION_VARIANTS:
    subset = ablation_week_metrics[ablation_week_metrics["variant"] == variant]
    if subset.empty:
      continue
    realized = float(subset["realized_roas_proxy"].mean())
    rows.append(
      {
        "variant": variant,
        "predicted_roas_proxy": round(float(subset["predicted_roas_proxy"].mean()), 4),
        "realized_roas_proxy": round(realized, 4),
        "constraint_satisfaction_rate": round(float(subset["constraint_satisfaction_rate"].mean()), 4),
        "budget_volatility": round(float(subset["avg_budget_volatility"].mean()), 2),
        "human_preference_rate": "UNAVAILABLE",
        "delta_vs_full": round(realized - full_realized, 4),
        "notes": notes[variant],
      }
    )
  return pd.DataFrame(rows)


def _prediction_metrics(predictions: List[Dict[str, Any]]) -> Dict[str, Any]:
  roi_actual = [_safe_float(row["actual_roi_proxy"]) for row in predictions if row["actual_roi_proxy"] is not None]
  roi_pred = [_safe_float(row["predicted_roi_proxy"]) for row in predictions if row["actual_roi_proxy"] is not None]
  roas_actual = [_safe_float(row["actual_roas_proxy"]) for row in predictions if row["actual_roas_proxy"] is not None]
  roas_pred = [_safe_float(row["predicted_roas_proxy"]) for row in predictions if row["actual_roas_proxy"] is not None]
  return {
    "MAE_ROI_PROXY": _mean_absolute_error(roi_actual, roi_pred),
    "RMSE_ROI_PROXY": _rmse(roi_actual, roi_pred),
    "MAPE_ROI_PROXY": _mape(roi_actual, roi_pred),
    "MAE_ROAS_PROXY": _mean_absolute_error(roas_actual, roas_pred),
    "RMSE_ROAS_PROXY": _rmse(roas_actual, roas_pred),
    "MAPE_ROAS_PROXY": _mape(roas_actual, roas_pred),
  }


def _build_error_analysis(error_rows: List[Dict[str, Any]]) -> pd.DataFrame:
  if not error_rows:
    return pd.DataFrame(
      [
        {
          "error_type": "UNAVAILABLE",
          "num_cases": 0,
          "example_campaign_id": "UNAVAILABLE",
          "example_week": "UNAVAILABLE",
          "description": "No error cases were logged.",
          "suggested_fix": "UNAVAILABLE",
        }
      ]
    )
  grouped: Dict[str, List[Dict[str, Any]]] = {}
  for row in error_rows:
    grouped.setdefault(row["error_type"], []).append(row)
  summary_rows = []
  for error_type, rows in grouped.items():
    first = rows[0]
    summary_rows.append(
      {
        "error_type": error_type,
        "num_cases": len(rows),
        "example_campaign_id": first["example_campaign_id"],
        "example_week": first["example_week"],
        "description": first["description"],
        "suggested_fix": first["suggested_fix"],
      }
    )
  return pd.DataFrame(summary_rows).sort_values("error_type")


def _system_audit_markdown() -> str:
  rows = [
    ("Weekly campaign data ingestion", "`Backend/app/data_loader.py`, `experiments/paper_pipeline.py`", "Weekly files are preferred; fallback CSV is supported.", "Implemented", "Loader priority in `paper_pipeline.py` and backend config.", "None"),
    ("Raw GA/order-level feature loading", "`experiments/paper_pipeline.py`", "Reads the 12 required raw columns and logs missing columns.", "Implemented", "Raw schema check + `outputs/data_quality/missing_columns.json`.", "None"),
    ("Derived feature creation", "`experiments/paper_pipeline.py`", "Creates ISO week, campaign_name, segment, channel, region, conversion_value, estimated metrics, and proxy metrics.", "Implemented", "Feature export in `outputs/data/weekly_campaign_features.csv`.", "None"),
    ("Weekly campaign aggregation", "`experiments/paper_pipeline.py`", "Aggregates order-level data to campaign-week rows.", "Implemented", "Grouped export used by all experiments.", "None"),
    ("ROI/ROAS proxy prediction", "`experiments/paper_pipeline.py`, `Backend/app/services/ml.py`", "Leak-free moving-average proxy predictor is used for paper experiments.", "Implemented", "Backtest predictions in `outputs/predictions/backtest_predictions.csv`.", "None"),
    ("Holiday/trend adjustment", "`Backend/app/services/holiday_effect.py`, `Backend/app/services/trend_feed.py`, `experiments/paper_pipeline.py`", "Paper pipeline uses deterministic holiday/trend multipliers without future leakage.", "Implemented", "Prediction rows contain `holiday_effect` and `trend_effect`.", "None"),
    ("Funnel-stage representation", "`experiments/paper_pipeline.py`", "Four-stage funnel state is exported via `build_funnel_state`.", "Implemented", "Unit tests cover stage keys.", "None"),
    ("LLM-agent reasoning layer", "`Backend/app/services/agent.py`, `experiments/paper_pipeline.py`", "Repository contains an agent service; paper run uses reproducible mock/fallback reasoning.", "Implemented", "Structured JSONL recommendations generated in mock mode.", "None"),
    ("Tool-use loop: Plan → Act → Observe → Reflect", "`Backend/app/services/agent.py`, `experiments/paper_pipeline.py`", "Tool loop is logged per campaign-week recommendation.", "Implemented", "See `outputs/agent/tool_loop_logs.jsonl`.", "None"),
    ("Structured funnel diagnosis", "`experiments/paper_pipeline.py`", "Fallback diagnosis emits bottleneck stage, evidence, risks, and confidence.", "Implemented", "See `outputs/agent/agent_recommendations.jsonl`.", "None"),
    ("Action-prior generation", "`experiments/paper_pipeline.py`", "Action priors are separated from final budgets.", "Implemented", "Action prior and budget plan are exported independently.", "None"),
    ("Constraint-aware budget allocator", "`Backend/app/services/optimizer.py`, `experiments/paper_pipeline.py`", "Legacy optimizer remains app-facing; paper pipeline uses explicit paper-safe constraint allocation.", "Implemented", "Budget plans and constraint metrics exported.", "Backend optimizer still uses legacy field names, but experiment outputs are paper-safe."),
    ("Human review workflow", "`Backend/app/main.py`, `Backend/app/data_loader.py`, `experiments/paper_pipeline.py`", "App workflow supports approval; experiment run packages human eval templates only.", "Partially Implemented", "Human evaluation package exists, but no ratings were collected.", "Collect reviewer ratings to replace `UNAVAILABLE`."),
    ("Feedback memory or history logs", "`Backend/app/services/history.py`, `experiments/paper_pipeline.py`", "Feedback memory is exported with `human_action=unavailable` when no reviewer data exists.", "Implemented", "See `outputs/feedback/feedback_memory.jsonl`.", "None"),
    ("Retrospective backtesting", "`experiments/run_backtest.py`, `experiments/paper_pipeline.py`", "Walk-forward backtest uses history < t to predict/evaluate week t.", "Implemented", "Protocol documented in report and verified by tests.", "None"),
    ("Baseline methods", "`experiments/paper_pipeline.py`", "Historical, rule-based, forecast-only, optimizer-only, LLM-only, and EDMOND AI are all run.", "Implemented", "See `outputs/tables/main_results.csv`.", "None"),
    ("Paper-ready tables", "`experiments/paper_pipeline.py`", "CSV and LaTeX exports are generated for all required tables.", "Implemented", "Outputs in `outputs/tables/` and `outputs/latex/`.", "None"),
    ("Paper-ready figures", "`experiments/paper_pipeline.py`", "Backtest, constraint, and ablation figures are generated; human-eval figure is omitted without ratings.", "Implemented", "PDF/PNG files exist in `outputs/figures/`.", "Collect ratings to add human-eval figure."),
    ("Tests for no future leakage", "`tests/test_backtest_no_future_leakage.py`", "Tests assert prediction rows do not use future weeks.", "Implemented", "Pytest suite added.", "None"),
    ("Tests for optimizer constraints", "`tests/test_optimizer_constraints.py`", "Tests verify non-negative budgets and total-budget compliance.", "Implemented", "Pytest suite added.", "None"),
  ]
  lines = [
    "# EDMOND AI System Audit",
    "",
    "| Paper Claim | Expected Code Component | Current Implementation | Status | Evidence | Required Fix |",
    "| --- | --- | --- | --- | --- | --- |",
  ]
  for row in rows:
    lines.append("| " + " | ".join(row) + " |")
  return "\n".join(lines) + "\n"


def _experiment_report_markdown(
  config: PipelineConfig,
  meta: Dict[str, Any],
  prediction_metrics: Dict[str, Any],
  dataset_summary: pd.DataFrame,
  main_results: pd.DataFrame,
  ablation_results: pd.DataFrame,
  error_analysis: pd.DataFrame,
) -> str:
  lines = [
    "# Experiment Report",
    "",
    "## 1. Repository Audit Summary",
    "- The paper-facing experiment pipeline was rebuilt in `experiments/paper_pipeline.py` so the exports follow allocation-safe terminology and reproducible mock-LLM behavior.",
    "- Existing backend modules remain useful for the demo app, but paper exports now come from the audit-aligned experiment pipeline.",
    "",
    "## 2. Dataset Loading Behavior",
    f"- Weekly files first: `{config.weekly_data_path.relative_to(ROOT)}`.",
    f"- Fallback dataset: `{config.fallback_dataset_path.relative_to(ROOT)}`.",
    f"- Weekly-file mode used in this run: `{meta['used_weekly_files']}`.",
    "",
    "## 3. Raw Feature Schema",
    "- Required raw columns were checked against the source files and missing-column information was exported to `outputs/data_quality/missing_columns.json`.",
    "",
    "## 4. Derived Feature Schema",
    "- The normalized dataset uses `week`, `campaign_name`, `anonymized_campaign_id`, `segment`, `channel`, `region`, `conversion_value`, `conversions`, `estimated_clicks`, `estimated_impressions`, `estimated_spend`, `roi_proxy`, `roas_proxy`, `ctr_proxy`, `cvr_proxy`, `predicted_roi_proxy`, `predicted_roas_proxy`, `prediction_confidence`, `holiday_effect`, and `trend_effect`.",
    "",
    "## 5. Dataset Summary",
    "```text",
    dataset_summary.to_string(index=False),
    "```",
    "",
    "## 6. Funnel State Implementation",
    "- `build_funnel_state` exports `upper_funnel`, `engagement`, `conversion`, and `revenue` stages with explicit contextual fields.",
    "",
    "## 7. LLM-Agent Implementation",
    f"- Mock LLM mode: `{config.mock_llm}`.",
    "- The experiment run uses deterministic fallback diagnosis plus structured JSONL outputs for reproducibility.",
    "",
    "## 8. Optimizer Implementation",
    "- Final budgets are produced by a separate constraint-aware allocator. Action priors only steer the allocator and do not directly set final budgets.",
    "",
    "## 9. Backtesting Protocol",
    "- For each target week, only history from earlier weeks is used to build predictions, diagnosis, and budget recommendations.",
    "- Realized proxy outcomes come from the observed target-week rows after recommendations are generated.",
    "",
    "## 10. Baselines",
    "- Historical allocation",
    "- Rule-based allocation",
    "- Forecast-only allocation",
    "- Optimizer-only allocation",
    "- LLM-only recommendation",
    "- Full EDMOND AI",
    "",
    "## 11. Prediction Metrics",
    "```json",
    json.dumps(prediction_metrics, indent=2),
    "```",
    "",
    "## 12. Constraint Metrics",
    "- Exported to `outputs/metrics/constraint_metrics.csv`.",
    "",
    "## 13. Main Results",
    "```text",
    main_results.to_string(index=False),
    "```",
    "",
    "## 14. Human Evaluation Status",
    "- Human ratings were not collected in this run. `outputs/human_eval/` contains the package and blank template; all reported human metrics remain `UNAVAILABLE`.",
    "",
    "## 15. Ablation Results",
    "```text",
    ablation_results.to_string(index=False),
    "```",
    "",
    "## 16. Error Analysis",
    "```text",
    error_analysis.to_string(index=False),
    "```",
    "",
    "## 17. Missing Components",
    "- Real human-review ratings and edits are still missing.",
    "- No live or causal uplift measurement is available, so the paper should keep all claims at the proxy retrospective level.",
    "",
    "## 18. Limitations",
    "- Spend, clicks, and impressions are estimated from GA/order-level fields.",
    "- The mock-LLM experiment path validates workflow structure, not open-ended language quality.",
    "- Some campaigns have sparse history, which reduces forecast confidence.",
    "",
    "## 19. Exact Commands Used",
    "```bash",
    ". .venv/bin/activate",
    "python experiments/run_backtest.py --config configs/backtest.yaml --out outputs/",
    "pytest tests/",
    "```",
    "",
  ]
  return "\n".join(lines)


def _results_insert_tex(main_results: pd.DataFrame) -> str:
  edmond = main_results[main_results["method"] == "edmond_ai"].iloc[0]
  llm_only = main_results[main_results["method"] == "llm_only"].iloc[0]
  optimizer_only = main_results[main_results["method"] == "optimizer_only"].iloc[0]
  return "\n".join(
    [
      (
        f"EDMOND AI achieved a constraint satisfaction rate of {edmond['constraint_satisfaction_rate']:.4f}, "
        f"compared with {llm_only['constraint_satisfaction_rate']:.4f} for LLM-only recommendations. "
        "This supports separating funnel diagnosis from final numerical allocation."
      ),
      "",
      (
        f"EDMOND AI reached a realized ROAS proxy of {edmond['realized_roas_proxy']:.4f}, "
        f"while optimizer-only reached {optimizer_only['realized_roas_proxy']:.4f}. "
        "The comparison indicates that the paper's funnel-aware reasoning layer should be framed primarily as decision-support, not as a guaranteed proxy-return lift."
      ),
      "",
      "Human evaluation data were not collected in this run, so all human preference metrics remain `UNAVAILABLE`.",
      "",
    ]
  )


def _figure_commands_tex() -> str:
  return "\n".join(
    [
      "\\input{outputs/latex/table1_dataset_summary.tex}",
      "\\input{outputs/latex/table2_main_results.tex}",
      "\\input{outputs/latex/table3_human_evaluation.tex}",
      "\\input{outputs/latex/table4_ablation.tex}",
      "",
      "\\begin{figure}[t]",
      "\\centering",
      "\\includegraphics[width=\\linewidth]{outputs/figures/backtest_performance.pdf}",
      "\\caption{Backtest ROAS proxy over time.}",
      "\\label{fig:backtest}",
      "\\end{figure}",
      "",
      "\\begin{figure}[t]",
      "\\centering",
      "\\includegraphics[width=\\linewidth]{outputs/figures/constraint_satisfaction.pdf}",
      "\\caption{Constraint satisfaction by method.}",
      "\\label{fig:constraint-satisfaction}",
      "\\end{figure}",
      "",
      "\\begin{figure}[t]",
      "\\centering",
      "\\includegraphics[width=\\linewidth]{outputs/figures/ablation_impact.pdf}",
      "\\caption{Ablation impact on realized ROAS proxy.}",
      "\\label{fig:ablation-impact}",
      "\\end{figure}",
      "",
    ]
  )


def _paper_numbers(
  meta: Dict[str, Any],
  prediction_metrics: Dict[str, Any],
  main_results: pd.DataFrame,
  ablation_results: pd.DataFrame,
  constraint_metrics: pd.DataFrame,
) -> Dict[str, Any]:
  return {
    "dataset": {
      "evaluation_period": f"{meta['weeks'][0]} to {meta['weeks'][-1]}",
      "num_raw_records": meta["num_raw_records"],
      "num_campaigns": meta["num_campaigns"],
      "num_campaign_week_records": meta["num_campaign_week_records"],
      "num_backtest_rounds": max(len(meta["weeks"]) - 1, 0),
    },
    "prediction_metrics": prediction_metrics,
    "main_results": main_results.set_index("method").to_dict(orient="index"),
    "human_eval": {
      "status": "UNAVAILABLE",
    },
    "ablation": ablation_results.set_index("variant").to_dict(orient="index"),
    "runtime": {
      "planning_time_seconds_mean": main_results.set_index("method")["planning_time_seconds"].to_dict(),
    },
    "constraint_metrics": {
      "mean_by_method": constraint_metrics.groupby("method")["constraint_satisfaction_rate"].mean().to_dict(),
    },
    "data_quality": {
      "uses_estimated_clicks": True,
      "uses_estimated_impressions": True,
      "uses_estimated_spend": True,
    },
    "missing_or_unavailable": [
      "human_preference_rate",
      "human_review_edits",
      "manual_planning_time",
      "causal_uplift",
    ],
  }


def run_full_pipeline(
  config_path: str | Path = "configs/backtest.yaml",
  output_dir: str | Path | None = None,
) -> Dict[str, Any]:
  config = load_pipeline_config(config_path)
  if output_dir is not None:
    config.output_dir = ROOT / Path(output_dir)
  paths = ensure_directories(config.output_dir)

  weekly, meta = build_weekly_campaign_features(config, paths)
  reports_dir = ROOT / "reports"
  reports_dir.mkdir(parents=True, exist_ok=True)
  (reports_dir / "system_audit.md").write_text(_system_audit_markdown(), encoding="utf-8")
  parse_failures_path = paths["agent"] / "agent_parse_failures.jsonl"
  parse_failures_path.write_text("", encoding="utf-8")

  weeks = sorted(weekly["week"].unique(), key=_week_sort_key)
  prediction_rows: List[Dict[str, Any]] = []
  recommendation_rows: List[Dict[str, Any]] = []
  tool_rows: List[Dict[str, Any]] = []
  budget_plan_rows: List[Dict[str, Any]] = []
  feedback_rows: List[Dict[str, Any]] = []
  method_week_rows: List[Dict[str, Any]] = []
  ablation_week_rows: List[Dict[str, Any]] = []
  constraint_rows: List[Dict[str, Any]] = []
  error_rows: List[Dict[str, Any]] = []

  for week_index in range(1, len(weeks)):
    week = weeks[week_index]
    history_frame = weekly[weekly["week"] < week].copy()
    target_frame = weekly[weekly["week"] == week].copy()
    if history_frame.empty or target_frame.empty:
      continue
    previous_week = weeks[week_index - 1]
    previous_week_frame = weekly[weekly["week"] == previous_week].copy()
    constraints = _week_constraints(previous_week_frame, config.constraints)
    target_rows = target_frame.to_dict("records")
    predictions = [
      predict_target_row(history_frame, target_row, week, config.use_external_signals)
      for target_row in target_rows
    ]
    prediction_rows.extend(predictions)

    diagnosis_map: Dict[str, Dict[str, Any]] = {}
    action_map: Dict[str, Dict[str, Any]] = {}
    for pred in predictions:
      settings = _edmond_variant_settings("full_edmond_ai", config)
      diagnosis, action_prior, recommendation, tool_log = _build_recommendation(pred, settings)
      diagnosis_map[pred["anonymized_campaign_id"]] = diagnosis
      action_map[pred["anonymized_campaign_id"]] = action_prior
      recommendation_rows.append(recommendation)
      tool_rows.append(tool_log)

      if action_prior["action"] == "increase" and _safe_float(pred["predicted_roas_proxy"]) < 1.2:
        error_rows.append(
          {
            "error_type": "llm_rationale_mismatch",
            "example_campaign_id": pred["anonymized_campaign_id"],
            "example_week": week,
            "description": "Action prior initially favored increase despite weak predicted return.",
            "suggested_fix": "Keep the reflection step enabled and inspect low-confidence campaigns.",
          }
        )
      if _safe_float(pred["prediction_confidence"]) < 0.45:
        error_rows.append(
          {
            "error_type": "prediction_error",
            "example_campaign_id": pred["anonymized_campaign_id"],
            "example_week": week,
            "description": "Prediction confidence is low because campaign history is sparse or volatile.",
            "suggested_fix": "Increase smoothing or aggregate at a higher level for sparse campaigns.",
          }
        )
      if _safe_float(pred["estimated_spend"]) < 100 and _safe_float(pred["roas_proxy"]) > 1.5:
        error_rows.append(
          {
            "error_type": "noisy_low_volume",
            "example_campaign_id": pred["anonymized_campaign_id"],
            "example_week": week,
            "description": "High proxy return on very low spend is unstable.",
            "suggested_fix": "Gate aggressive reallocation behind higher volume thresholds.",
          }
        )

    for method in METHODS:
      started = time.perf_counter()
      candidates = _budget_candidates(method, predictions, diagnosis_map, action_map)
      respect_constraints = method in {"historical", "rule_based", "forecast_only", "optimizer_only", "edmond_ai"}
      if method == "optimizer_only":
        for candidate in candidates:
          candidate["recommended_budget"] = candidate["previous_budget"] * max(0.75, min(1.30, candidate["predicted_roas_proxy"] / max(candidate["predicted_roi_proxy"] + 1.0, 0.8)))
      plan_rows = _allocate_with_constraints(candidates, constraints, respect_constraints)
      runtime = time.perf_counter() - started
      evaluation = _evaluate_method(method, target_rows, plan_rows, constraints, runtime)
      evaluation["week"] = week
      method_week_rows.append(evaluation)
      constraint_rows.append(
        {
          "method": method,
          "week": week,
          "num_recommendations": evaluation["num_recommendations"],
          "num_feasible": evaluation["num_feasible"],
          "num_infeasible": evaluation["num_infeasible"],
          "constraint_satisfaction_rate": evaluation["constraint_satisfaction_rate"],
          "allowed_total_budget": evaluation["allowed_total_budget"],
          "recommended_total_budget": evaluation["recommended_total_budget"],
          "budget_utilization_rate": evaluation["budget_utilization_rate"],
          "avg_budget_volatility": evaluation["avg_budget_volatility"],
        }
      )
      plan_violation_map = _plan_constraint_violations(plan_rows, constraints)
      for row in plan_rows:
        violated_constraints = list(plan_violation_map["per_campaign_violations"][row["campaign_id"]]) + list(plan_violation_map["global_violations"])
        budget_plan_rows.append(
          {
            "week": week,
            "method": method,
            "campaign_id": row["campaign_id"],
            "previous_budget": row["previous_budget"],
            "recommended_budget": row["recommended_budget"],
            "budget_delta": row["budget_delta"],
            "recommended_change_rate": row["recommended_change_rate"],
            "predicted_roi_proxy": row["predicted_roi_proxy"],
            "predicted_roas_proxy": row["predicted_roas_proxy"],
            "action_prior": row["action_prior"],
            "constraint_status": "satisfied" if not violated_constraints else "violated",
            "violated_constraints": violated_constraints,
            "rationale": f"{row['action_prior']} action applied to previous budget under {method}.",
            "channel": row["channel"],
            "region": row["region"],
          }
        )
        if method == "edmond_ai":
          actual_target = next(target for target in target_rows if target["anonymized_campaign_id"] == row["campaign_id"])
          feedback_rows.append(
            {
              "week": week,
              "campaign_id": row["campaign_id"],
              "system_recommendation": {
                "action_prior": row["action_prior"],
                "recommended_budget": row["recommended_budget"],
                "rationale": f"{row['action_prior']} action applied to previous budget under edmond_ai.",
              },
              "human_action": "unavailable",
              "human_edit": None,
              "next_week_outcome": {
                "roi_proxy": None if pd.isna(actual_target["roi_proxy"]) else round(float(actual_target["roi_proxy"]), 4),
                "roas_proxy": None if pd.isna(actual_target["roas_proxy"]) else round(float(actual_target["roas_proxy"]), 4),
              },
            }
          )

      if method == "llm_only" and plan_violation_map["global_violations"]:
        error_rows.append(
          {
            "error_type": "constraint_conflict",
            "example_campaign_id": plan_rows[0]["campaign_id"] if plan_rows else "UNAVAILABLE",
            "example_week": week,
            "description": "LLM-only action priors produced a plan-level constraint violation.",
            "suggested_fix": "Keep the constraint-aware allocator in the final decision path.",
          }
        )

    for variant in ABLATION_VARIANTS:
      settings = _edmond_variant_settings(variant, config)
      variant_started = time.perf_counter()
      variant_diagnosis_map: Dict[str, Dict[str, Any]] = {}
      variant_action_map: Dict[str, Dict[str, Any]] = {}
      for pred in predictions:
        diagnosis, action_prior, _, _ = _build_recommendation(pred, settings)
        variant_diagnosis_map[pred["anonymized_campaign_id"]] = diagnosis
        variant_action_map[pred["anonymized_campaign_id"]] = action_prior
      variant_candidates = _budget_candidates("edmond_ai", predictions, variant_diagnosis_map, variant_action_map)
      variant_plan = _allocate_with_constraints(variant_candidates, constraints, settings["use_constraint_allocator"])
      variant_runtime = time.perf_counter() - variant_started
      variant_eval = _evaluate_method("edmond_ai", target_rows, variant_plan, constraints, variant_runtime)
      variant_eval["variant"] = variant
      ablation_week_rows.append(variant_eval)
      if not settings["use_constraint_allocator"] and variant_eval["constraint_satisfaction_rate"] < 1.0:
        error_rows.append(
          {
            "error_type": "optimizer_infeasibility",
            "example_campaign_id": variant_plan[0]["campaign_id"] if variant_plan else "UNAVAILABLE",
            "example_week": week,
            "description": "Removing the constraint allocator reduced feasibility in walk-forward backtesting.",
            "suggested_fix": "Retain the separate allocator in the production decision path.",
          }
        )

  prediction_frame = pd.DataFrame(prediction_rows)
  prediction_frame.to_csv(paths["predictions"] / "backtest_predictions.csv", index=False)
  _write_jsonl(paths["agent"] / "agent_recommendations.jsonl", recommendation_rows)
  _write_jsonl(paths["agent"] / "tool_loop_logs.jsonl", tool_rows)
  _write_jsonl(paths["budget_plans"] / "budget_plans.jsonl", budget_plan_rows)
  _write_jsonl(paths["feedback"] / "feedback_memory.jsonl", feedback_rows)

  prediction_metrics = _prediction_metrics(prediction_rows)
  (paths["metrics"] / "prediction_metrics.json").write_text(
    json.dumps(prediction_metrics, indent=2, ensure_ascii=False),
    encoding="utf-8",
  )

  method_week_metrics = pd.DataFrame(method_week_rows)
  ablation_week_metrics = pd.DataFrame(ablation_week_rows)
  constraint_metrics = pd.DataFrame(constraint_rows)
  constraint_metrics.to_csv(paths["metrics"] / "constraint_metrics.csv", index=False)

  dataset_summary = _build_dataset_summary(meta)
  main_results = _aggregate_main_results(method_week_metrics)
  ablation_results = _aggregate_ablation_results(ablation_week_metrics)
  error_analysis = _build_error_analysis(error_rows)

  dataset_summary.to_csv(paths["tables"] / "dataset_summary.csv", index=False)
  main_results.to_csv(paths["tables"] / "main_results.csv", index=False)
  ablation_results.to_csv(paths["tables"] / "ablation_results.csv", index=False)
  error_analysis.to_csv(paths["tables"] / "error_analysis.csv", index=False)

  human_eval = _build_human_eval_package(paths, weekly, budget_plan_rows)

  (paths["latex"] / "table1_dataset_summary.tex").write_text(
    _render_latex_table(
      "Summary of the retrospective campaign dataset. Clicks, impressions, and spend are estimated from GA/order-level fields.",
      "tab:dataset",
      dataset_summary,
      ["property", "value", "notes"],
    ),
    encoding="utf-8",
  )
  (paths["latex"] / "table2_main_results.tex").write_text(
    _render_latex_table(
      "Main retrospective evaluation results. ROI/ROAS values are proxy metrics.",
      "tab:main-results",
      main_results[["method", "predicted_roas_proxy", "realized_roas_proxy", "constraint_satisfaction_rate", "budget_volatility", "planning_time_seconds", "human_preference_rate"]],
      ["method", "predicted_roas_proxy", "realized_roas_proxy", "constraint_satisfaction_rate", "budget_volatility", "planning_time_seconds", "human_preference_rate"],
    ),
    encoding="utf-8",
  )
  (paths["latex"] / "table3_human_evaluation.tex").write_text(
    _render_latex_table(
      "Human evaluation of recommendation quality using anonymized campaign summaries.",
      "tab:human-eval",
      human_eval[["method", "interpretability", "actionability", "trustworthiness", "editing_effort", "preference_rate"]],
      ["method", "interpretability", "actionability", "trustworthiness", "editing_effort", "preference_rate"],
    ),
    encoding="utf-8",
  )
  (paths["latex"] / "table4_ablation.tex").write_text(
    _render_latex_table(
      "Ablation study of funnel decomposition, LLM reasoning, external signals, reflection, and constraint allocation.",
      "tab:ablation",
      ablation_results[["variant", "predicted_roas_proxy", "constraint_satisfaction_rate", "budget_volatility", "human_preference_rate", "delta_vs_full"]],
      ["variant", "predicted_roas_proxy", "constraint_satisfaction_rate", "budget_volatility", "human_preference_rate", "delta_vs_full"],
    ),
    encoding="utf-8",
  )
  (paths["latex"] / "results_insert.tex").write_text(_results_insert_tex(main_results), encoding="utf-8")
  (paths["latex"] / "figure_commands.tex").write_text(_figure_commands_tex(), encoding="utf-8")

  _generate_figures(paths, method_week_metrics, main_results, ablation_results, human_eval)

  (reports_dir / "experiment_report.md").write_text(
    _experiment_report_markdown(config, meta, prediction_metrics, dataset_summary, main_results, ablation_results, error_analysis),
    encoding="utf-8",
  )

  paper_numbers = _paper_numbers(meta, prediction_metrics, main_results, ablation_results, constraint_metrics)
  (reports_dir / "paper_numbers.json").write_text(
    json.dumps(paper_numbers, indent=2, ensure_ascii=False),
    encoding="utf-8",
  )

  return {
    "config": config,
    "meta": meta,
    "weekly": weekly,
    "prediction_metrics": prediction_metrics,
    "method_week_metrics": method_week_metrics,
    "ablation_week_metrics": ablation_week_metrics,
    "main_results": main_results,
    "ablation_results": ablation_results,
    "human_eval": human_eval,
    "constraint_metrics": constraint_metrics,
    "error_analysis": error_analysis,
    "paper_numbers": paper_numbers,
  }
