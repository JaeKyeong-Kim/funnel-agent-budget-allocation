# EDMOND AI Anonymous Reproducibility Package

This repository is an anonymous artifact package for the EDMOND AI EMNLP Industry Track submission.

It includes:
- anonymized pipeline code for preprocessing, walk-forward backtesting, and paper table generation
- an example configuration with synthetic paths only
- a synthetic data generator and demo runner
- aggregate paper metrics and tables that do not expose raw enterprise data
- an anonymization validation script and report

It does not include:
- proprietary enterprise data
- API keys or environment-specific secrets
- internal endpoints, screenshots, or branding assets
- unrelated product code not needed for paper reproduction
- original repository history

## What A User Can Do With This Package

1. Inspect the anonymized source code used for the paper pipeline.
2. Generate a small synthetic dataset with the same schema family as the private source data.
3. Run a retrospective backtest on the synthetic dataset.
4. Render paper-style markdown and LaTeX tables from the output CSV files.
5. Verify that the release package does not contain common identity leaks.

## Quick Start

### 1. Install dependencies

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

### 2. Generate synthetic data

```bash
python scripts/generate_synthetic_data.py --config configs/example_config.yaml
```

This creates:
- `demo_data/synthetic_orders.csv`
- `demo_data/weekly/*.csv`
- `demo_data/synthetic_data_summary.json`

### 3. Run the demo backtest

```bash
python scripts/run_demo_backtest.py --config configs/example_config.yaml --out demo_outputs
```

This produces:
- weekly feature exports
- prediction files
- agent traces
- aggregate metrics
- paper tables and figure inputs

### 4. Export paper tables

```bash
python scripts/generate_paper_tables.py --input-dir demo_outputs/tables --output-dir demo_outputs/paper_tables
```

### 5. Run the anonymization check

```bash
python scripts/check_anonymization.py --root . --output anonymization_report.txt
```

## Repository Structure

- `experiments/paper_pipeline.py`
  Main anonymized paper pipeline for feature construction, forecasting proxies, agent recommendations, budget allocation, evaluation, and artifact export.
- `scripts/generate_synthetic_data.py`
  Creates a small neutral demo dataset for end-to-end execution.
- `scripts/run_demo_backtest.py`
  Runs the full pipeline on the synthetic dataset.
- `scripts/generate_paper_tables.py`
  Converts aggregate CSV outputs into markdown and LaTeX tables.
- `scripts/check_anonymization.py`
  Scans the repository for likely identity leaks.
- `configs/example_config.yaml`
  Example config using only synthetic paths and placeholder-friendly column names.
- `paper_results/`
  Aggregate metrics from the paper-ready run.
- `demo_data/`
  Included synthetic sample data for immediate execution.

## Aggregate Results Included

The following anonymized aggregate artifacts are included:
- `paper_results/paper_numbers.json`
- `paper_results/tables/dataset_summary.csv`
- `paper_results/tables/main_results.csv`
- `paper_results/tables/ablation_results.csv`
- `paper_results/tables/human_evaluation.csv`
- `paper_results/tables/error_analysis.csv`
- `paper_results/metrics/prediction_metrics.json`
- `paper_results/metrics/constraint_metrics.csv`

## Dataset Overview

See `DATASET_OVERVIEW.md` for a description of:
- the private source data at a high level
- the anonymized schema family exposed in this package
- the synthetic sample dataset included here

## Notes

- The shipped aggregate paper files contain no raw customer, campaign, or company identifiers.
- The demo workflow does not require external APIs.
- The included synthetic data is for artifact inspection only and is not intended to match private production distributions exactly.
