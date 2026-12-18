# FinOpsFlow: Cloud Cost Intelligence & Unit Economics Engine

**FinOpsFlow** is a local Python, DuckDB, and Parquet data pipeline designed to ingest raw multi-cloud billing records, normalize them into the **FinOps Open Cost and Usage Specification (FOCUS)** schema, and compute unit-economics KPIs alongside automated cost anomaly detection.

## Architecture & Pipeline Flow

1. **Synthetic Billing Generation (`scripts/01_generate_mock_data.py`)**
   - Generates multi-service cloud usage and billing datasets with realistic daily spend patterns, resource tags, and injected cost spikes for testing.
2. **Parquet & DuckDB Ingestion (`scripts/02_ingest_to_parquet_and_duckdb.py`)**
   - Converts raw CSV/JSON billing exports into columnar **Parquet** storage and loads analytical tables into a local **DuckDB** database (`finopsflow.duckdb`).
3. **FOCUS Schema Normalization (`scripts/03_focus_normalization.py`)**
   - Standardizes provider-specific billing columns into unified FOCUS dimensions (`BilledCost`, `EffectiveCost`, `ServiceCategory`, `ChargeCategory`, `ResourceId`, and allocation tags).
4. **Unit Economics & Anomaly Detection (`scripts/04_finops_kpis_and_anomalies.py`)**
   - Calculates daily and service-level cost metrics, unit cost per workload/customer metric, rolling spend baselines, and statistical spend anomalies.

## Tech Stack

- **Language:** Python 3.x
- **Data Processing:** `pandas`, `pyarrow`
- **Analytical Engine:** `DuckDB`
- **Data Standard:** FinOps FOCUS Schema

## Running Locally

1. Install dependencies: `pip install -r requirements.txt`
2. Run the pipeline scripts sequentially from `D:\FinOpsFlow`:
   - `python scripts/01_generate_mock_data.py`
   - `python scripts/02_ingest_to_parquet_and_duckdb.py`
   - `python scripts/03_focus_normalization.py`
   - `python scripts/04_finops_kpis_and_anomalies.py`
