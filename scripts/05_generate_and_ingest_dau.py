"""Generate and ingest synthetic Daily Active Users (DAU) data into DuckDB.

Creates a reproducible 90-day DAU dataset (2026-09-01 to 2026-11-29) aligned
with the existing FinOpsFlow billing window across customer-facing and
internal product business units (Premium-SaaS, Core-Platform, Data-Science).
Shared-Infra is intentionally excluded from direct DAU so downstream dbt
models can allocate shared infrastructure spend proportionally.

Outputs:
    - data_raw/dau_daily.csv
    - data_parquet/dau_daily.parquet
    - DuckDB table: raw_dau_daily (leaves existing Week 1-2 tables untouched)
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

import duckdb

START_DATE = date(2026, 9, 1)
NUM_DAYS = 90
SEED = 42

BU_PROFILES = {
    "Premium-SaaS": {"base_dau": 12000, "daily_growth": 18.0, "noise_pct": 0.04, "weekend_factor": 0.72, "sessions_per_user": 4.2},
    "Core-Platform": {"base_dau": 18000, "daily_growth": 25.0, "noise_pct": 0.035, "weekend_factor": 0.78, "sessions_per_user": 3.5},
    "Data-Science": {"base_dau": 1200, "daily_growth": 3.0, "noise_pct": 0.06, "weekend_factor": 0.45, "sessions_per_user": 5.8},
}

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_CSV = REPO_ROOT / "data_raw" / "dau_daily.csv"
PARQUET_FILE = REPO_ROOT / "data_parquet" / "dau_daily.parquet"
DB_FILE = REPO_ROOT / "finopsflow.duckdb"


def generate_dau_rows() -> list[dict[str, object]]:
    rng = random.Random(SEED)
    rows: list[dict[str, object]] = []

    for offset in range(NUM_DAYS):
        current_date = START_DATE + timedelta(days=offset)
        is_weekend = current_date.weekday() >= 5

        for bu, cfg in BU_PROFILES.items():
            trend = cfg["base_dau"] + cfg["daily_growth"] * offset
            season = cfg["weekend_factor"] if is_weekend else 1.0
            jitter = rng.uniform(1.0 - cfg["noise_pct"], 1.0 + cfg["noise_pct"])
            dau = max(1, int(round(trend * season * jitter)))

            new_user_rate = rng.uniform(0.015, 0.035)
            new_users = max(1, int(round(dau * new_user_rate)))
            sessions = max(dau, int(round(dau * cfg["sessions_per_user"] * rng.uniform(0.92, 1.08))))

            rows.append(
                {
                    "activity_date": current_date.isoformat(),
                    "BusinessUnit": bu,
                    "daily_active_users": dau,
                    "new_users": new_users,
                    "total_sessions": sessions,
                    "is_weekend": is_weekend,
                }
            )
    return rows


def main() -> None:
    RAW_CSV.parent.mkdir(parents=True, exist_ok=True)
    PARQUET_FILE.parent.mkdir(parents=True, exist_ok=True)

    rows = generate_dau_rows()
    fieldnames = [
        "activity_date",
        "BusinessUnit",
        "daily_active_users",
        "new_users",
        "total_sessions",
        "is_weekend",
    ]

    with RAW_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    csv_sql = RAW_CSV.as_posix().replace("'", "''")
    pq_sql = PARQUET_FILE.as_posix().replace("'", "''")

    con = duckdb.connect(str(DB_FILE))
    try:
        con.execute(
            f"""
            CREATE OR REPLACE TABLE raw_dau_daily AS
            SELECT
                CAST(activity_date AS DATE) AS activity_date,
                CAST(BusinessUnit AS VARCHAR) AS BusinessUnit,
                CAST(daily_active_users AS INTEGER) AS daily_active_users,
                CAST(new_users AS INTEGER) AS new_users,
                CAST(total_sessions AS INTEGER) AS total_sessions,
                CAST(is_weekend AS BOOLEAN) AS is_weekend
            FROM read_csv_auto('{csv_sql}', header=true)
            """
        )
        con.execute(f"COPY raw_dau_daily TO '{pq_sql}' (FORMAT PARQUET)")

        summary = con.execute(
            """
            SELECT
                COUNT(*) AS row_count,
                MIN(activity_date) AS min_date,
                MAX(activity_date) AS max_date,
                COUNT(DISTINCT BusinessUnit) AS bu_count,
                SUM(daily_active_users) AS total_dau_days
            FROM raw_dau_daily
            """
        ).fetchone()
        by_bu = con.execute(
            """
            SELECT
                BusinessUnit,
                COUNT(*) AS days,
                ROUND(AVG(daily_active_users), 0) AS avg_dau,
                MIN(daily_active_users) AS min_dau,
                MAX(daily_active_users) AS max_dau
            FROM raw_dau_daily
            GROUP BY BusinessUnit
            ORDER BY avg_dau DESC
            """
        ).fetchall()
        tables = [r[0] for r in con.execute("SHOW TABLES").fetchall()]
    finally:
        con.close()

    print(f"CSV written:     {RAW_CSV}")
    print(f"Parquet written: {PARQUET_FILE}")
    print(f"raw_dau_daily summary: {summary}")
    print(f"By BusinessUnit: {by_bu}")
    print(f"All DuckDB tables: {tables}")


if __name__ == "__main__":
    main()
