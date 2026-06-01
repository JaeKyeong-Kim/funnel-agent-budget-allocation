from __future__ import annotations

from statistics import mean
from typing import Dict, List, Optional, Tuple

from app.services.holiday_effect import HolidayEffect, from_holiday_context, no_effect
from app.services.trend_feed import TrendSignal, compute_trend_signal


def _safe_div(numerator: float, denominator: float) -> float:
  if not denominator:
    return 0.0
  return numerator / denominator


def _segment_multiplier(segment: str) -> float:
  segment = (segment or "").lower()
  if "new" in segment:
    return 1.05
  if "reactivated" in segment:
    return 1.08
  if "returning" in segment:
    return 1.0
  return 0.95


def generate_predictions(
  campaigns: List[Dict],
  holiday_context: Optional[Dict] = None,
  trend_context: Optional[Dict] = None,
) -> Tuple[List[Dict], Dict]:
  """
  Generate per-campaign ROI/ROAS predictions with holiday + trend adjustments.

  Two independent multiplier layers (applied multiplicatively):

  Layer 1 — Holiday Effect (holiday_effect.py, up to ×1.7):
    - Blattberg & Briesch (2012): demand buildup curve
    - Tellis (2004): advertising elasticity seasonality
    - Goldfarb & Tucker (2011): CPM auction dynamics
    - Ailawadi et al. (2009): category-specific timing

  Layer 2 — Market/News Signal (trend_feed.py, up to ×1.08):
    - Tellis (2004): media context effect — category news raises ad elasticity 5-15%
    - Vakratsas & Ambler (1999): category awareness amplifies brand ad response
    - Lodish et al. (1995): news-driven interest increases effectiveness by up to 12%

  net predictedROI = base_ROI × holiday_roi_mult × trend_roi_mult
  """
  predictions: List[Dict] = []
  rois = [campaign.get("roi", 0) for campaign in campaigns if campaign.get("roi")]
  baseline_roi = mean(rois) if rois else 2.0

  # Compute holiday effect ONCE — applies uniformly to all campaigns this week
  h_effect: HolidayEffect = from_holiday_context(holiday_context)

  # Compute trend/news signal effect ONCE (Tellis 2004 media context)
  # trend_context is a pre-computed dict from compute_trend_signal() or live computation
  if trend_context and isinstance(trend_context, dict):
    t_roi_mult    = trend_context.get("roiMultiplier", 1.0)
    t_spend_mult  = trend_context.get("spendMultiplier", 1.0)
    t_avg_rel     = trend_context.get("avgRelevance", 0.65)
    t_top_source  = trend_context.get("topSource", "rule_based")
    t_citations   = trend_context.get("citations", [])
    t_active      = t_roi_mult > 1.001
  else:
    t_roi_mult   = 1.0
    t_spend_mult = 1.0
    t_avg_rel    = 0.65
    t_top_source = "rule_based"
    t_citations  = []
    t_active     = False

  for campaign in campaigns:
    ctr = _safe_div(campaign.get("clicks", 0), campaign.get("impressions", 0))
    cvr = _safe_div(campaign.get("conversions", 0), campaign.get("clicks", 0))
    roi = campaign.get("roi", baseline_roi)
    roas = campaign.get("roas", 1.5)
    spend = campaign.get("spend", 1) or 1
    volatility = min(0.3, abs(roi - baseline_roi) / baseline_roi)

    ctr_bonus = (ctr - 0.02) * 120
    cvr_bonus = (cvr - 0.03) * 100
    momentum = 1 + (ctr_bonus + cvr_bonus) / 400
    segment_boost = _segment_multiplier(campaign.get("segment"))

    # Base predictions (existing heuristic model)
    base_roi  = max(0, roi * momentum * segment_boost)
    base_roas = max(1, roas * (momentum * 0.95))

    # Layer 1: Holiday ROI multiplier (Tellis 2004: net = demand / √CPM)
    # Layer 2: Trend/news ROI multiplier (Tellis 2004 media context, Vakratsas & Ambler 1999)
    # Applied multiplicatively — independent causal channels
    predicted_roi  = round(base_roi  * h_effect.roi_multiplier * t_roi_mult, 2)
    predicted_roas = round(base_roas * ((h_effect.roi_multiplier * t_roi_mult) * 0.9 + 0.1), 2)

    volume_factor = min(1, campaign.get("clicks", 0) / 1500)
    stability = 1 - volatility
    confidence = max(0.35, min(0.95, 0.4 + volume_factor * 0.4 + stability * 0.2))

    pred: Dict = {
      "campaignId": campaign["id"],
      "campaign": campaign["campaign"],
      "predictedROI": predicted_roi,
      "predictedROAS": predicted_roas,
      "confidenceScore": round(confidence, 3),
      "featureImportance": {
        # ctr/cvr: derived from actual per-campaign deltas vs. baseline
        "ctr": round(abs(ctr_bonus) / 100, 2),
        "cvr": round(abs(cvr_bonus) / 120, 2),
        # spend/segment/region: heuristic priors (not SHAP / trained importance)
        "spend": 0.35,
        "segment": 0.15,
        "region": 0.1,
        # holiday_proximity: computed from academic demand curve (Blattberg & Briesch 2012)
        "holiday_proximity": round(h_effect.roi_multiplier - 1.0, 4) if h_effect.is_active() else 0.0,
        # trend_signal: media context effect (Tellis 2004, Vakratsas & Ambler 1999)
        "trend_signal": round(t_roi_mult - 1.0, 4) if t_active else 0.0,
      },
    }

    # Attach holiday explanation when active
    if h_effect.is_active():
      pred["holidayEffect"] = {
        "holiday": h_effect.holiday_name,
        "daysAway": h_effect.days_away,
        "phase": h_effect.phase,
        "demandMultiplier": h_effect.demand_multiplier,
        "cpmMultiplier": h_effect.cpm_multiplier,
        "roiMultiplier": h_effect.roi_multiplier,
        "categoryRelevance": h_effect.category_relevance,
        "citations": h_effect.citations,
      }

    # Attach trend/news signal explanation when active
    if t_active:
      pred["trendEffect"] = {
        "roiMultiplier": t_roi_mult,
        "spendMultiplier": t_spend_mult,
        "avgRelevance": t_avg_rel,
        "topSource": t_top_source,
        "citations": t_citations,
      }

    predictions.append(pred)

  metadata = {
    "version": "heuristic-1.0.0",
    "trainedOn": len(campaigns),
    "baselineROI": round(baseline_roi, 2),
    "holidayEffect": {
      "active": h_effect.is_active(),
      "holiday": h_effect.holiday_name,
      "phase": h_effect.phase,
      "roiMultiplier": h_effect.roi_multiplier,
      "spendMultiplier": h_effect.spend_multiplier,
    } if h_effect.is_active() else {"active": False},
    "trendEffect": {
      "active": t_active,
      "roiMultiplier": t_roi_mult,
      "spendMultiplier": t_spend_mult,
      "avgRelevance": t_avg_rel,
      "topSource": t_top_source,
    } if t_active else {"active": False},
  }

  return predictions, metadata
