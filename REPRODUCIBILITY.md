# Reproducibility Notes

## Scope

This release is designed for anonymous artifact inspection. It supports:
- synthetic data generation with the same schema family used by the paper pipeline
- walk-forward retrospective backtesting on synthetic data
- regeneration of paper-style aggregate tables from CSV outputs
- review of aggregate metrics reported in `paper_results/`

This release does not include:
- proprietary enterprise datasets
- external API credentials
- production dashboards or deployment assets
- non-anonymized logs or screenshots

## Recommended Reproduction Flow

```bash
docker compose build
docker compose run --rm edmond python scripts/generate_synthetic_data.py --config configs/example_config.yaml
docker compose run --rm edmond python scripts/run_demo_backtest.py --config configs/example_config.yaml --out demo_outputs
docker compose run --rm edmond python scripts/generate_paper_tables.py --input-dir demo_outputs/tables --output-dir demo_outputs/paper_tables
docker compose run --rm edmond python scripts/check_anonymization.py --root . --output anonymization_report.txt
```

The same workflow can be run locally without Docker, but Docker is the primary path documented for artifact inspection.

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
