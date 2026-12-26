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

## SQL Validation & KPI Queries

Standalone read-only SQL files validate pipeline integrity and support analytical reporting against `finopsflow.duckdb` without modifying any Python script logic:

* `finops_checks.sql`: Runs 7 data-quality and reconciliation checks covering table row counts, null checks across all 11 `focus_billing` columns, raw-to-FOCUS row and spend reconciliation (`raw_aws_cur` and `raw_azure_billing` vs. `focus_billing`), negative/zero cost sanity, date coverage, business-unit totals, and anomaly summary stats.
* `finops_kpi_queries.sql`: Runs 7 analytical queries covering provider spend share, business-unit AWS vs. Azure splits, service-category unit economics, top 10 cloud services, monthly spend trends, top 10 surges vs. the 7-day rolling baseline, and detailed excess-spend reporting for flagged anomalies.

### Running the SQL Files (Read-Only)

Execute either file locally via Python and DuckDB:

```bash
python -c "import duckdb; con = duckdb.connect('finopsflow.duckdb', read_only=True); stmts = [s.strip() for s in open('finops_checks.sql', encoding='utf-8').read().split(';') if any(l.strip() and not l.strip().startswith('--') for l in s.splitlines())]; [print(f'\n--- Check {i+1} ---\n' + str(con.execute(s).fetchall())) for i, s in enumerate(stmts)]"
python -c "import duckdb; con = duckdb.connect('finopsflow.duckdb', read_only=True); stmts = [s.strip() for s in open('finops_kpi_queries.sql', encoding='utf-8').read().split(';') if any(l.strip() and not l.strip().startswith('--') for l in s.splitlines())]; [print(f'\n--- Query {i+1} ---\n' + str(con.execute(s).fetchall())) for i, s in enumerate(stmts)]"
```

### Verified Baseline Results (2026-09-01 to 2026-11-29)

* **Scale & Reconciliation:** 1,000,000 `USD` billing rows total—500,000 AWS (`$1,532,220.15`, `49.99%`) and 500,000 Azure (`$1,532,663.28`, `50.01%`)—with `0` nulls, `0` negative/zero-cost rows, and exact raw-to-FOCUS row and spend parity.
* **Normalized Schema (`focus_billing`):** `ProviderName`, `BillingAccountId`, `ChargePeriodStart`, `ServiceName`, `ServiceCategory`, `RegionId`, `ResourceId`, `ConsumedQuantity`, `BilledCost`, `BillingCurrency`, and `BusinessUnit`.
* **Business-Unit Spend (`kpi_bu_spend`):** `Premium-SaaS` (`$1,070,472.89`, `34.93%`), `Core-Platform` (`$921,224.10`, `30.06%`), `Data-Science` (`$614,070.77`, `20.04%`), and `Shared-Infra` (`$459,115.66`, `14.98%`). Pre-rounded unit totals sum to `$3,064,883.42` (`100.01%`) vs. the unrounded provider sum of `$3,064,883.43` (`$0.01` rounding drift).
* **Unit Economics:** Effective cost per consumed unit sits between `$0.2488` and `$0.2513` across all 10 provider/service-category pairs, led by Compute (`AmazonEC2` `$614,967.21` and `Virtual Machines` `$614,276.90`).
* **Flagged Anomalies (`kpi_anomalies`):** 5 spikes between `2026-09-28` and `2026-11-17` (`27.2%` to `46.0%` above the 7-day rolling baseline), totaling `$2,774.31` in excess spend—led by `Premium-SaaS / Compute` on `2026-11-17` (`$6,852.33` vs. `$4,694.66` baseline; `$2,157.67` excess).
