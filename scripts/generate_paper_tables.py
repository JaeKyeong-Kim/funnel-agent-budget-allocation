from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def _to_markdown_table(frame: pd.DataFrame) -> str:
  headers = list(frame.columns)
  widths = [max(len(str(column)), frame[column].astype(str).map(len).max() if not frame.empty else 0) for column in headers]

  def _format_row(values: list[str]) -> str:
    return "| " + " | ".join(value.ljust(widths[idx]) for idx, value in enumerate(values)) + " |"

  lines = [
    _format_row([str(column) for column in headers]),
    "| " + " | ".join("-" * widths[idx] for idx in range(len(headers))) + " |",
  ]
  for _, row in frame.iterrows():
    lines.append(_format_row([str(row[column]) for column in headers]))
  return "\n".join(lines) + "\n"


def _write_exports(frame: pd.DataFrame, output_dir: Path, stem: str) -> None:
  output_dir.mkdir(parents=True, exist_ok=True)
  (output_dir / f"{stem}.md").write_text(_to_markdown_table(frame), encoding="utf-8")
  (output_dir / f"{stem}.tex").write_text(frame.to_latex(index=False), encoding="utf-8")


def main() -> None:
  parser = argparse.ArgumentParser(description="Generate markdown and LaTeX tables from aggregate CSV outputs.")
  parser.add_argument("--input-dir", type=str, default="paper_results/tables")
  parser.add_argument("--output-dir", type=str, default="paper_results/rendered_tables")
  args = parser.parse_args()

  input_dir = ROOT / args.input_dir
  output_dir = ROOT / args.output_dir
  table_files = {
    "dataset_summary": "dataset_summary.csv",
    "main_results": "main_results.csv",
    "ablation_results": "ablation_results.csv",
    "human_evaluation": "human_evaluation.csv",
    "error_analysis": "error_analysis.csv",
  }

  for stem, filename in table_files.items():
    frame = pd.read_csv(input_dir / filename)
    _write_exports(frame, output_dir, stem)

  summary = pd.DataFrame(
    [
      {"artifact": stem, "source_csv": filename, "rendered_markdown": f"{stem}.md", "rendered_latex": f"{stem}.tex"}
      for stem, filename in table_files.items()
    ]
  )
  _write_exports(summary, output_dir, "table_manifest")


if __name__ == "__main__":
  main()
