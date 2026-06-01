# EDMOND AI Anonymous Artifact Repository

This repository is an anonymous artifact package for the EDMOND AI EMNLP Industry Track submission.

It supports two use cases:
- application mode: run the backend and frontend and inspect the same end-user workflow shown in the paper
- reproducibility mode: run the synthetic backtest pipeline and regenerate paper-style aggregate outputs

If a user provides a dataset with the required schema, this package launches the same application structure included in the development system: overview, prediction panels, EDMOND agent analysis, optimization controls, week comparison, approval flow, and backtest views. If a user also provides `OPENAI_API_KEY`, the LLM-backed analysis paths are enabled. Without that key, the application still runs with fallback logic.

## What Is Included

- `Backend/`
  FastAPI backend for campaign ingestion, forecasting, agent analysis, optimization, approval flow, and backtesting.
- `Frontend/`
  React application for the interactive budget-planning workflow.
- `docker-compose.yml`
  Docker-first application launcher.
- `scripts/`
  Utility scripts for synthetic data, backtesting, table export, anonymization checks, and weekly dataset splitting.
- `experiments/`
  Paper-oriented retrospective pipeline.
- `paper_results/`
  Aggregate anonymized paper outputs.
- `docs/edmond_overview_nocaption.png`
  High-level system overview image.

## What A User Needs

To run the interactive application with their own data, a user needs:
- Docker Desktop or Docker Engine with Docker Compose
- a compatible campaign CSV placed at `Dataset/campaign_data.csv`
- optionally, `OPENAI_API_KEY` for full LLM-driven analysis and chat
- optionally, `NEWSAPI_KEY` for live external trend enrichment

Without `OPENAI_API_KEY`, the application still runs and uses offline fallback analysis.

## System Overview

![EDMOND overview](docs/edmond_overview_nocaption.png)

The system has four major parts:

- Inputs
  Campaign data, external signals, and business constraints are loaded into the backend.
- EDMOND Agent
  The agent reads campaign state, calls tools, produces funnel diagnosis, and proposes action priors.
- Optimizer
  The optimizer converts action priors into feasible budget recommendations under constraints.
- Outputs
  The UI shows recommendations, explanations, histories, comparisons, and approval states.

## Quick Start For End Users

### 1. Prepare environment variables

Copy the template:

```bash
cp .env.example .env
```

Minimal `.env`:

```env
OPENAI_API_KEY=
NEWSAPI_KEY=
```

Notes:
- `OPENAI_API_KEY` is optional but recommended.
- If `OPENAI_API_KEY` is empty, the app runs in offline fallback mode.
- `NEWSAPI_KEY` is optional.

### 2. Add your dataset

Create a local dataset directory and put your flat CSV there:

```bash
mkdir -p Dataset
```

Required file location:

```text
Dataset/campaign_data.csv
```

If you already have data prepared for the original development repository, this anonymous package expects the same CSV schema, but with the filename `campaign_data.csv` instead of the original private filename.

Required columns for application mode:
- `order_date`
- `Customer_ID`
- `order_ID`
- `Zip code`
- `customer_order_type`
- `Items`
- `Quantity`
- `gross_sales`
- `net_sales`
- `Discount`
- `ESUITE`
- `ColorPlay`
- `Stylist assigned`
- `Number of Accounts with same email`
- `OtherCustomerID_Same_Email`
- `First_Order_Date`
- `Last Order date prior to this order`
- `Session campaign`
- `Session source / medium`
- `Ecommerce purchases`
- `Purchase revenue`

Minimum columns that are strictly consumed by the current backend processing path:
- `order_date`
- `Session campaign`
- `Session source / medium`
- `customer_order_type`
- `Zip code`
- `Purchase revenue`
- `net_sales`
- `gross_sales`
- `Ecommerce purchases`
- `Quantity`
- `Items`
- `Discount`

For large datasets, split the CSV by week before starting Docker:

```bash
python scripts/split_data_simple.py
```

This creates:
- `Dataset/weekly/*.csv`
- `Dataset/weekly/_weekly_summary.txt`

The backend automatically uses weekly files if they exist.

### 3. Start the application

```bash
docker compose up --build
```

This starts:
- backend on port `8000`
- frontend on port `5173`

### 4. Open the UI

Open the frontend in your browser using the host and port exposed by Docker Compose.

With the default compose file:
- frontend port: `5173`
- backend API port: `8000`

If the stack starts correctly and the dataset schema matches, the visible UI should match the application structure described in the original system:
- overview and dataset status
- ML and heuristic predictions
- EDMOND analysis and recommendations
- constraint-aware optimization
- week-to-week comparison
- approval workflow
- retrospective reporting

### 5. Verify that the application is healthy

From another terminal:

```bash
docker compose ps
docker compose port backend 8000
```

If the dataset is loaded correctly, the backend health endpoint reports:
- status
- dataset path
- number of loaded weeks

## User Workflow

The application is organized around the same operational workflow described in the paper.

### Data Overview

- load available weeks
- inspect campaign rows and summary statistics
- verify that the dataset was ingested correctly

### AI Insights And Recommendations

- view predicted metrics
- inspect agent explanations and funnel diagnoses
- see offline fallback analysis if no LLM key is configured

### Budget Allocation

- edit constraints
- trigger optimization
- compare baseline and optimized plans

### Week-to-Week Planning

- review next-period scenario changes
- compare weeks and observe projected budget shifts

### Review And Approve

- inspect proposed plans
- review history and workflow state
- approve or modify allocations

### Backtest

- run or inspect retrospective performance summaries

## Dataset Schema

The backend expects a flat CSV that follows the same schema family as the original application data. For the interactive app, the safest assumption is that users should provide the exact column set listed above.

Core derived fields are built from:
- `order_date` for ISO week creation
- `Session campaign` and `Session source / medium` for campaign labeling and channel inference
- `customer_order_type` for segment inference
- `Zip code` for region bucketing
- `Purchase revenue`, `net_sales`, `gross_sales`, `Ecommerce purchases`, `Quantity`, `Items`, and `Discount` for conversion value, spend proxy, clicks, impressions, ROI, and ROAS

See:
- `DATASET_OVERVIEW.md`
- `Backend/app/config.py`
- `Backend/app/data_loader.py`
- `scripts/generate_synthetic_data.py`

## Reproducibility Mode

The repository also includes a paper-oriented synthetic pipeline:

```bash
python scripts/generate_synthetic_data.py --config configs/example_config.yaml
python scripts/run_demo_backtest.py --config configs/example_config.yaml --out demo_outputs
python scripts/generate_paper_tables.py --input-dir demo_outputs/tables --output-dir demo_outputs/paper_tables
```

## Files To Read First

- `USER_GUIDE.md`
- `DATASET_OVERVIEW.md`
- `REPRODUCIBILITY.md`
- `ANONYMIZATION_CHECKLIST.md`

## Important Notes

- This repository does not include proprietary enterprise data.
- Aggregate paper files in `paper_results/` are anonymized summaries only.
- The interactive application can run without live LLM access, but the richest agent behavior requires `OPENAI_API_KEY`.
- The exact business outcomes depend on the user-provided dataset.
- A user will not see a valid app state with an arbitrary CSV; the dataset must match the required schema.
