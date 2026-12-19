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

## Project Structure

```text
FinOpsFlow/
├── scripts/
│   ├── 01_generate_mock_data.py
│   ├── 02_ingest_to_parquet_and_duckdb.py
│   ├── 03_focus_normalization.py
│   └── 04_finops_kpis_and_anomalies.py
├── data_raw/            # Local AWS & Azure raw billing datasets (gitignored)
├── data_parquet/        # Local Parquet storage layer (gitignored)
├── finopsflow.duckdb    # Local DuckDB database (gitignored)
├── DATA_DICTIONARY.md
├── requirements.txt
├── .gitignore
└── README.md
```

## Documentation

- See [`DATA_DICTIONARY.md`](./DATA_DICTIONARY.md) for details on the AWS and Azure raw billing layer, Parquet storage, DuckDB analytical tables, normalized FOCUS dimensions, and KPI outputs.

## Summary & FinOps Focus Areas

- **Multi-Cloud Normalization:** Combines separate AWS and Azure billing schemas into a single FOCUS-aligned analytical structure.
- **Columnar Storage & Local Analytics:** Uses Parquet and DuckDB for fast local querying without external cloud warehouse overhead.
- **Unit Economics & Cost Governance:** Tracks spend trends, unit-cost metrics, rolling baselines, and unusual spend spikes across services.
- **Reproducible Setup:** Core logic, dependency pins, and documentation are structured so the pipeline can be executed sequentially from a local Python environment.
