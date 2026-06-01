# User Guide

This guide explains how a new user can run the EDMOND AI application from this repository and what is required for the app to look and behave like the development version.

## 1. Prerequisites

- Docker with Docker Compose
- a campaign dataset in CSV format with the required schema
- optional `OPENAI_API_KEY` for full LLM analysis and chat
- optional `NEWSAPI_KEY` for live trend/news enrichment

## 2. Directory Setup

Create these local paths:

```bash
mkdir -p Dataset
cp .env.example .env
```

Put your dataset here:

```text
Dataset/campaign_data.csv
```

If you are reusing data from the original internal repository, rename the flat file to `campaign_data.csv` before running this anonymous package.

Required columns for full compatibility:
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

Columns the backend definitely reads during aggregation:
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

## 3. Optional Data Preparation

If the flat CSV is large, split it into weekly files:

```bash
python scripts/split_data_simple.py
```

Why:
- faster startup
- lower memory use
- easier week-level navigation in the app

If `Dataset/weekly/*.csv` exists, the backend prefers those files automatically.

## 4. Configure API Keys

Edit `.env`:

```env
OPENAI_API_KEY=
NEWSAPI_KEY=
```

Behavior:
- no `OPENAI_API_KEY`: the application uses offline fallback analysis
- with `OPENAI_API_KEY`: the agent can generate richer LLM-based analysis
- no `NEWSAPI_KEY`: trend enrichment falls back to non-live logic

The application does not require an LLM token to boot. It does require `OPENAI_API_KEY` if the user expects the full LLM-backed recommendation and chat behavior instead of fallback outputs.

## 5. Start The Application

```bash
docker compose up --build
```

This launches:
- `backend`
- `frontend`

## 6. Check That It Started Correctly

Use:

```bash
docker compose ps
docker compose port backend 8000
```

Expected backend behavior:
- `status: ok`
- dataset path visible
- nonzero loaded week count if your dataset is valid

## 7. Open The Frontend

Open the host and port published by the `frontend` service.

Default port:
- `5173`

## 8. What You Should See

The same application structure used in the development repository is included here:
- overview/data table
- predictions panel
- EDMOND analysis and recommendations
- constraints and optimization controls
- week comparison and planning
- approval workflow
- backtest reporting

That statement is true only if:
- the dataset schema matches the required columns
- backend services start successfully
- the frontend can reach the backend
- the user supplies `OPENAI_API_KEY` when they want full LLM-backed behavior

## 9. If LLM Features Do Not Appear

Check:
- `.env` exists
- `OPENAI_API_KEY` is set
- Docker was restarted after editing `.env`
- backend logs do not show API errors

The app still runs without a key, but some panels will show offline fallback outputs instead of full agent reasoning.

## 10. Common Problems

### The backend says dataset not found

Check:
- file path is `Dataset/campaign_data.csv`
- the file is readable
- if using weekly files, they are in `Dataset/weekly/`

### The frontend loads but shows no data

Check:
- backend is healthy
- dataset columns match the required schema listed in this guide
- frontend is calling the backend successfully

If the CSV uses different column names, the backend will not derive campaign rows correctly.

### Optimization does not run

Check:
- the selected week has valid campaign rows
- constraint values are valid
- backend logs for request errors

## 11. Synthetic Demo Mode

If you do not yet have a dataset, use the built-in synthetic demo:

```bash
python scripts/generate_synthetic_data.py --config configs/example_config.yaml
python scripts/run_demo_backtest.py --config configs/example_config.yaml --out demo_outputs
```

This is useful for quick validation, but it is not the same as running the full interactive application on a real dataset.
