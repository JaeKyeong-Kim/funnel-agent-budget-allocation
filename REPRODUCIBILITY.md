# Reproducibility Notes

## Scope

This release supports both:
- interactive application execution with user-supplied data
- synthetic reproduction of the paper-oriented retrospective pipeline

This release still does not include:
- proprietary enterprise datasets
- external API credentials
- non-anonymized logs or screenshots

## Recommended Reproduction Flow

```bash
docker compose build
docker compose up --build
```

For paper reproduction without a user dataset:

```bash
python scripts/generate_synthetic_data.py --config configs/example_config.yaml
python scripts/run_demo_backtest.py --config configs/example_config.yaml --out demo_outputs
python scripts/generate_paper_tables.py --input-dir demo_outputs/tables --output-dir demo_outputs/paper_tables
python scripts/check_anonymization.py --root . --output anonymization_report.txt
```

Docker is the primary path for the interactive application. The paper pipeline can also be run locally.

## Included Aggregate Paper Metrics

- `paper_results/paper_numbers.json`
- `paper_results/tables/dataset_summary.csv`
- `paper_results/tables/main_results.csv`
- `paper_results/tables/ablation_results.csv`
- `paper_results/tables/human_evaluation.csv`
- `paper_results/tables/error_analysis.csv`
- `paper_results/metrics/prediction_metrics.json`
- `paper_results/metrics/constraint_metrics.csv`

## Synthetic Data

The synthetic generator creates:
- a flat CSV file at `demo_data/synthetic_orders.csv`
- weekly split CSV files in `demo_data/weekly/`

The synthetic records use neutral identifiers only:
- `campaign_###`
- `segment_a`, `segment_b`, ...
- generic channel/source labels
- region codes without personal or enterprise identifiers

## Validation

The anonymization check scans text files for:
- email-like strings
- API key patterns
- banned company and author tokens
- internal URLs
- absolute local file paths
- references to raw proprietary dataset filenames
- environment-file references

Any findings are written to `anonymization_report.txt`.
