from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
  sys.path.insert(0, str(ROOT))

from experiments.paper_pipeline import run_full_pipeline


def _ensure_demo_data(config_path: str) -> None:
  import yaml

  config = yaml.safe_load((ROOT / config_path).read_text(encoding="utf-8"))
  flat_path = ROOT / config["fallback_dataset_path"]
  if flat_path.exists():
    return
  subprocess.run(
    [sys.executable, str(ROOT / "scripts" / "generate_synthetic_data.py"), "--config", config_path],
    check=True,
    cwd=ROOT,
  )


def main() -> None:
  parser = argparse.ArgumentParser(description="Run the anonymized demo backtest on synthetic data.")
  parser.add_argument("--config", type=str, default="configs/example_config.yaml")
  parser.add_argument("--out", type=str, default="demo_outputs")
  args = parser.parse_args()

  _ensure_demo_data(args.config)
  result = run_full_pipeline(config_path=args.config, output_dir=args.out)
  print(
    json.dumps(
      {
        "dataset_rows": int(result["meta"]["num_raw_records"]),
        "weeks": len(result["meta"]["weeks"]),
        "methods": result["main_results"]["method"].tolist(),
        "output_dir": args.out,
      },
      indent=2,
    )
  )


if __name__ == "__main__":
  main()
