# EDMOND AI Anonymous Reproducibility Package

This package contains an anonymous, minimal artifact release for the EDMOND AI EMNLP Industry Track submission.

Included assets:
- anonymized pipeline source code for preprocessing, walk-forward backtesting, and paper artifact export
- configuration templates with placeholder or synthetic paths only
- synthetic data generation scripts and a demo backtest runner
- aggregate paper result files with anonymized metrics only
- anonymization validation tooling

Omitted assets:
- proprietary enterprise data
- secrets and credential files
- screenshots, branding assets, and internal service endpoints
- git history from the original development repository
- frontend and backend application code not required for paper reproducibility

## Quick Start

1. Create a Python environment and install dependencies.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

2. Generate a synthetic demo dataset.

```bash
python scripts/generate_synthetic_data.py --config configs/example_config.yaml
```

3. Run the demo retrospective backtest.

```bash
python scripts/run_demo_backtest.py --config configs/example_config.yaml --out demo_outputs
```

4. Export markdown and LaTeX tables from the generated CSV files.

```bash
python scripts/generate_paper_tables.py --input-dir demo_outputs/tables --output-dir demo_outputs/paper_tables
```

5. Run the anonymization scan.

```bash
python scripts/check_anonymization.py --root . --output anonymization_report.txt
```

## Package Layout

- `experiments/`: anonymized source code for the paper pipeline
- `configs/`: example config and default constraint template
- `scripts/`: synthetic data generation, demo backtest, table export, and anonymization scan
- `paper_results/`: aggregate metrics included with the submission

## Notes

- The shipped `paper_results/` files contain aggregate metrics only.
- The demo workflow is synthetic and does not require external APIs.
- No proprietary identifiers or source datasets are included in this package.
