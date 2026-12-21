"""
02_ingest_to_parquet_and_duckdb.py

Ingests raw AWS and Azure billing datasets from `data_raw/` into columnar
Parquet files under `data_parquet/` and loads them into `finopsflow.duckdb`.

Key responsibilities:
- Converts raw multi-cloud billing exports into compressed Parquet storage.
- Creates or replaces raw analytical tables in the local DuckDB database.
- Prepares structured tables for downstream FOCUS schema normalization.
"""
import os
import time
import duckdb

RAW_DIR = "data_raw"
PARQUET_DIR = "data_parquet"
DB_PATH = "finopsflow.duckdb"
os.makedirs(PARQUET_DIR, exist_ok=True)

# 1. Connect to (or create) local DuckDB database
con = duckdb.connect(DB_PATH)
print(f"Connected to DuckDB database: {DB_PATH}\n")

# 2. Convert Raw CSVs -> Compressed Parquet files using DuckDB
files = [
    ("aws_cur_raw.csv", "aws_cur.parquet"),
    ("azure_billing_raw.csv", "azure_billing.parquet"),
]

for csv_name, pq_name in files:
    csv_path = os.path.join(RAW_DIR, csv_name)
    pq_path = os.path.join(PARQUET_DIR, pq_name)

    t0 = time.time()
    con.execute(f"""
        COPY (SELECT * FROM read_csv_auto('{csv_path}'))
        TO '{pq_path}' (FORMAT PARQUET, COMPRESSION ZSTD);
    """)
    elapsed = time.time() - t0

    csv_mb = os.path.getsize(csv_path) / (1024 * 1024)
    pq_mb = os.path.getsize(pq_path) / (1024 * 1024)
    savings = (1 - pq_mb / csv_mb) * 100

    print(f"{csv_name} ({csv_mb:.1f} MB) -> {pq_name} ({pq_mb:.1f} MB) | {savings:.1f}% smaller | {elapsed:.2f}s")

# 3. Create DuckDB tables/views pointing to the Parquet files
con.execute("""
    CREATE OR REPLACE VIEW raw_aws_cur AS
    SELECT * FROM read_parquet('data_parquet/aws_cur.parquet');
""")

con.execute("""
    CREATE OR REPLACE VIEW raw_azure_billing AS
    SELECT * FROM read_parquet('data_parquet/azure_billing.parquet');
""")

# 4. Run quick SQL sanity checks in DuckDB
print("\n--- AWS Spend by Product (DuckDB SQL) ---")
t_q1 = time.time()
aws_summary = con.execute("""
    SELECT
        "lineItem/ProductCode" AS aws_service,
        COUNT(*) AS row_count,
        ROUND(SUM("lineItem/UnblendedCost"), 2) AS total_cost_usd
    FROM raw_aws_cur
    GROUP BY 1
    ORDER BY total_cost_usd DESC
""").df()
print(aws_summary.to_string(index=False))
print(f"Query time: {(time.time() - t_q1) * 1000:.1f} ms")

print("\n--- Azure Spend by Meter Category (DuckDB SQL) ---")
t_q2 = time.time()
az_summary = con.execute("""
    SELECT
        MeterCategory AS azure_service,
        COUNT(*) AS row_count,
        ROUND(SUM(CostInBillingCurrency), 2) AS total_cost_usd
    FROM raw_azure_billing
    GROUP BY 1
    ORDER BY total_cost_usd DESC
""").df()
print(az_summary.to_string(index=False))
print(f"Query time: {(time.time() - t_q2) * 1000:.1f} ms")

con.close()
print("\nWeek 1 Complete! Parquet files and DuckDB database are ready.")
