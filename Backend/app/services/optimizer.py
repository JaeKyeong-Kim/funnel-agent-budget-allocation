from __future__ import annotations

import copy
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from app.services.holiday_effect import HolidayEffect, from_holiday_context, no_effect


def _is_locked(segment: str, locks: List[Dict]) -> bool:
  return any(lock["segment"] == segment and lock["locked"] for lock in locks)


def _channel_limit_map(channel_limits: List[Dict]) -> Dict[str, float]:
  return {limit["channel"]: limit["maxSpend"] for limit in channel_limits if limit["maxSpend"] > 0}


def _region_requirement_map(geo_requirements: List[Dict]) -> Dict[str, float]:
  return {req["region"]: req["minShare"] for req in geo_requirements if req["minShare"] > 0}


def run_optimization(
  campaigns: List[Dict],
  constraints: Dict,
  holiday_context: Optional[Dict] = None,
  trend_context: Optional[Dict] = None,
) -> Tuple[List[Dict], Dict, List[str]]:
  """
  Optimize budget allocation with holiday + trend-driven spend multipliers.

  Layer 1 — Holiday headroom (holiday_effect.py):
    Blattberg & Briesch (2012) demand curve + Tellis (2004) elasticity.
  Layer 2 — Trend/news headroom (trend_feed.py):
    Tellis (2004) media context + Vakratsas & Ambler (1999) awareness model.

  Both multipliers are applied multiplicatively to the greedy distribution headroom.
  """
  data = copy.deepcopy(campaigns)

  # Compute holiday effect for budget headroom scaling
  h_effect: HolidayEffect = from_holiday_context(holiday_context)

  # Trend/news spend multiplier (Tellis 2004, Vakratsas & Ambler 1999)
  t_spend_mult = trend_context.get("spendMultiplier", 1.0) if isinstance(trend_context, dict) else 1.0

  min_spend = constraints["minSpendPerCampaign"]
  max_budget = constraints["maxTotalBudget"]
  locks = constraints.get("segmentLocks", [])
  ctr_threshold = constraints.get("ctrThreshold", 0.5)
  channel_limits = _channel_limit_map(constraints.get("channelLimits", []))
  region_requirements = _region_requirement_map(constraints.get("geoRequirements", []))

  allocations: Dict[str, float] = {}
  channel_totals = defaultdict(float)
  locked_total = 0.0

  # Base allocation respecting locks/min spends
  for campaign in data:
    locked = _is_locked(campaign["segment"], locks)
    base = campaign["spend"] if locked else max(campaign["spend"], min_spend)
    allocations[campaign["id"]] = base
    channel_totals[campaign["channel"]] += base
    if locked:
      locked_total += base

  total_allocation = sum(allocations.values())

  # Scale down if base allocation exceeds budget (only non-locked)
  if total_allocation > max_budget:
    adjustable_ids = [
      campaign["id"]
      for campaign in data
      if not _is_locked(campaign["segment"], locks)
    ]
    adjustable_sum = sum(allocations[cid] for cid in adjustable_ids)
    if adjustable_sum > 0:
      scale = (max_budget - locked_total) / adjustable_sum if max_budget > locked_total else 0
      for cid in adjustable_ids:
        allocations[cid] *= max(scale, 0)
    total_allocation = sum(allocations.values())

  remaining = max(0.0, max_budget - total_allocation)

  # Greedy distribution toward high ROI/ROAS campaigns
  candidates = sorted(
    data,
    key=lambda c: (c.get("roi", 0) * 0.6) + (c.get("roas", 0) * 0.4),
    reverse=True,
  )

  while remaining > 1:
    allocated = False
    for campaign in candidates:
      if _is_locked(campaign["segment"], locks):
        continue
      if campaign.get("ctr", 0) < ctr_threshold:
        continue
      cid = campaign["id"]
      channel = campaign["channel"]
      limit = channel_limits.get(channel)
      channel_room = (
        max(0, limit - channel_totals[channel]) if limit else remaining
      )
      if limit and channel_room <= 0:
        continue

      # Scale headroom by holiday spend_multiplier (Blattberg & Briesch 2012)
      # and trend spend_multiplier (Tellis 2004 media context effect)
      # Both are multiplicative: more budget flows to high-ROI campaigns during
      # high-demand + high-awareness windows.
      headroom = campaign["spend"] * 0.6 * h_effect.spend_multiplier * t_spend_mult
      addition = min(remaining, headroom, channel_room)
      if addition <= 0:
        continue
      allocations[cid] += addition
      channel_totals[channel] += addition
      remaining -= addition
      allocated = True
      if remaining <= 1:
        break
    if not allocated:
      break

  # Geo requirements balancing
  total_budget = sum(allocations.values())
  constraint_notes: List[str] = []

  for region, min_share in region_requirements.items():
    target_amount = total_budget * (min_share / 100)
    region_ids = [c["id"] for c in data if c["region"].lower() == region.lower()]
    current_amount = sum(allocations[cid] for cid in region_ids)
    if current_amount >= target_amount or not region_ids:
      continue

    deficit = target_amount - current_amount
    donors = [
      c for c in data if c["id"] not in region_ids and not _is_locked(c["segment"], locks)
    ]
    recipients = [c for c in data if c["id"] in region_ids]
    if not donors or not recipients:
      constraint_notes.append(f"{region} minimum spend unmet (insufficient data)")
      continue

    per_recipient = deficit / len(recipients)
    for recipient in recipients:
      allocations[recipient["id"]] += per_recipient

    for donor in sorted(donors, key=lambda c: c.get("roi", 0)):
      cid = donor["id"]
      available = allocations[cid] - max(donor["spend"], min_spend)
      if available <= 0:
        continue
      deduction = min(available, deficit)
      allocations[cid] -= deduction
      deficit -= deduction
      if deficit <= 0:
        break

    if deficit > 0:
      constraint_notes.append(f"{region} regional requirement partially met (shortfall: {deficit:.0f})")

  optimized_campaigns: List[Dict] = []
  for campaign in data:
    cid = campaign["id"]
    new_spend = round(allocations[cid], 2)
    old_spend = campaign["spend"] or 1
    change_pct = ((new_spend - old_spend) / old_spend) * 100
    campaign["recommendedSpend"] = round(new_spend, 2)
    campaign["recommendedChange"] = round(change_pct, 2)
    optimized_campaigns.append(campaign)

  current_total_spend = sum(c["spend"] for c in campaigns)
  optimized_total_spend = sum(allocations.values())
  weighted_current_roi = (
    sum(c["roi"] * c["spend"] for c in campaigns) / current_total_spend
    if current_total_spend
    else 0
  )
  weighted_expected_roi = (
    sum(
      (c.get("predictedROI") or c.get("roi", 0)) * allocations[c["id"]]
      for c in optimized_campaigns
    )
    / optimized_total_spend
    if optimized_total_spend
    else 0
  )

  total_metrics = {
    "currentTotalSpend": round(current_total_spend, 2),
    "optimizedTotalSpend": round(optimized_total_spend, 2),
    "currentAvgROI": round(weighted_current_roi, 2),
    "optimizedAvgROI": round(weighted_expected_roi, 2),
    "improvementPercent": round(
      (weighted_expected_roi - weighted_current_roi) / weighted_current_roi * 100, 2
    )
    if weighted_current_roi
    else 0,
  }

  return optimized_campaigns, total_metrics, constraint_notes
