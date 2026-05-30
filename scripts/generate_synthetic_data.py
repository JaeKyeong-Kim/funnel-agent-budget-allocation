from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import yaml


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
  sys.path.insert(0, str(ROOT))


CHANNEL_TEMPLATES = [
  "google / cpc",
  "facebook / paid",
  "email / newsletter",
  "google / organic",
  "direct / none",
  "referral / partner",
]

SEGMENTS = ["segment_a", "segment_b", "segment_c", "segment_d"]
REGIONS = ["10100", "20200", "30300", "40400", "50500"]


def _load_config(config_path: str | Path) -> dict:
  return yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))


def generate_synthetic_dataset(
  config_path: str | Path = "configs/example_config.yaml",
  weeks: int = 12,
  campaigns: int = 14,
  events_per_campaign_week: int = 6,
  seed: int = 42,
) -> dict:
  config = _load_config(config_path)
  dataset_root = ROOT / config["dataset_root"]
  weekly_dir = ROOT / config["weekly_data_path"]
  flat_path = ROOT / config["fallback_dataset_path"]

  if dataset_root.exists():
    for child in dataset_root.iterdir():
      if child.is_dir():
        shutil.rmtree(child)
      else:
        child.unlink()
  dataset_root.mkdir(parents=True, exist_ok=True)
  weekly_dir.mkdir(parents=True, exist_ok=True)

  rng = random.Random(seed)
  base_date = datetime(2025, 1, 6)
  rows = []

  for week_idx in range(weeks):
    week_start = base_date + timedelta(days=7 * week_idx)
    seasonal_multiplier = 1.0 + ((week_idx % 6) - 2) * 0.03
    for campaign_idx in range(1, campaigns + 1):
      campaign_id = f"campaign_{campaign_idx:03d}"
      segment_label = SEGMENTS[(campaign_idx + week_idx) % len(SEGMENTS)]
      source_medium = CHANNEL_TEMPLATES[(campaign_idx + (week_idx * 2)) % len(CHANNEL_TEMPLATES)]
      region_code = REGIONS[(campaign_idx + week_idx) % len(REGIONS)]
      campaign_strength = 0.85 + (campaign_idx % 5) * 0.08
      for event_idx in range(events_per_campaign_week):
        order_date = week_start + timedelta(days=event_idx)
        quantity = rng.randint(1, 4)
        items = quantity + rng.randint(0, 2)
        conversions = rng.choice([0, 1, 1, 1, 2])
        revenue = round(max(0.0, rng.uniform(20.0, 140.0) * campaign_strength * seasonal_multiplier * max(conversions, 1)), 2)
        net_sales = round(revenue * rng.uniform(0.72, 0.92), 2)
        gross_sales = round(max(revenue, net_sales) * rng.uniform(1.00, 1.12), 2)
        discount = round(max(0.0, gross_sales - net_sales) * rng.uniform(0.05, 0.25), 2)
        rows.append(
          {
            "event_date": order_date.strftime("%Y-%m-%d"),
            "campaign_id": campaign_id,
            "source_medium": source_medium,
            "segment_label": segment_label,
            "region_code": region_code,
            "revenue": revenue,
            "net_sales": net_sales,
            "gross_sales": gross_sales,
            "conversions": conversions,
            "quantity": quantity,
            "items": items,
            "discount": discount,
          }
        )

  frame = pd.DataFrame(rows)
  frame.to_csv(flat_path, index=False)

  frame["week"] = pd.to_datetime(frame["event_date"]).dt.isocalendar().week.astype(int)
  frame["year"] = pd.to_datetime(frame["event_date"]).dt.isocalendar().year.astype(int)
  for (year, week), weekly_frame in frame.groupby(["year", "week"], sort=True):
    week_label = f"{year}-W{week:02d}"
    weekly_frame.drop(columns=["week", "year"]).to_csv(weekly_dir / f"{week_label}.csv", index=False)

  summary = {
    "rows": int(len(frame)),
    "weeks": weeks,
    "campaigns": campaigns,
    "events_per_campaign_week": events_per_campaign_week,
    "flat_path": str(flat_path.relative_to(ROOT)),
    "weekly_dir": str(weekly_dir.relative_to(ROOT)),
  }
  (dataset_root / "synthetic_data_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
  return summary


def main() -> None:
  parser = argparse.ArgumentParser(description="Generate a synthetic anonymized dataset for the EDMOND AI demo pipeline.")
  parser.add_argument("--config", type=str, default="configs/example_config.yaml")
  parser.add_argument("--weeks", type=int, default=12)
  parser.add_argument("--campaigns", type=int, default=14)
  parser.add_argument("--events-per-campaign-week", type=int, default=6)
  parser.add_argument("--seed", type=int, default=42)
  args = parser.parse_args()

  summary = generate_synthetic_dataset(
    config_path=args.config,
    weeks=args.weeks,
    campaigns=args.campaigns,
    events_per_campaign_week=args.events_per_campaign_week,
    seed=args.seed,
  )
  print(json.dumps(summary, indent=2))


if __name__ == "__main__":
  main()
