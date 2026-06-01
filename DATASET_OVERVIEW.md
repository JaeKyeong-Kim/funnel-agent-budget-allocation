# Dataset Overview

This repository does not contain the original enterprise dataset used in the study. Instead, it includes:
- a high-level description of the private data schema
- a synthetic sample dataset with neutral identifiers
- aggregate result files derived from the private study setting

## Private Data Summary

The private source data used in the paper is transaction-level marketing performance data aggregated into campaign-week records during preprocessing.

For the interactive application, the anonymous release preserves the same backend ingestion logic as the development system. That means application mode expects the same column family, with the flat file renamed to `Dataset/campaign_data.csv`.

Expected application columns:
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

Columns directly consumed by `Backend/app/data_loader.py`:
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

The released package does not include:
- raw campaign names
- customer identifiers
- enterprise-specific channel taxonomies
- exact production file names
- proprietary logs or screenshots

## Released Synthetic Data

The included synthetic dataset is stored at:
- `demo_data/synthetic_orders.csv`
- `demo_data/weekly/*.csv`

It uses only neutral identifiers:
- campaigns: `campaign_001`, `campaign_002`, ...
- segments: `segment_a`, `segment_b`, ...
- regions: generic numeric region codes
- channels: generic source-medium strings such as `google / cpc` and `facebook / paid`

The synthetic sample is intended for demo and paper-pipeline reproduction. It is not a drop-in replacement for the interactive app unless it is transformed into the application column schema.

## Synthetic Schema

The synthetic flat file contains these columns:
- `event_date`
- `campaign_id`
- `source_medium`
- `segment_label`
- `region_code`
- `revenue`
- `net_sales`
- `gross_sales`
- `conversions`
- `quantity`
- `items`
- `discount`

These map directly to the fields expected by `configs/example_config.yaml`.

## Derived Features

During preprocessing, the pipeline derives:
- ISO week identifiers
- anonymized campaign ids
- coarse channel buckets
- coarse region buckets
- conversion value
- estimated clicks
- estimated impressions
- estimated spend
- ROI proxy
- ROAS proxy
- CTR proxy
- CVR proxy
- prediction confidence
- budget recommendations

## Paper Result Files

The `paper_results/` directory contains only aggregate outputs such as:
- dataset summary counts
- main retrospective results
- ablation results
- prediction error summaries
- constraint satisfaction summaries

These files are included to support paper inspection without exposing row-level proprietary data.
