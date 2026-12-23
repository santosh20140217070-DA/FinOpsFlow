"""
04_finops_kpis_and_anomalies.py

Calculates FinOps unit-economics KPIs and detects unusual cloud spend spikes
from the normalized FOCUS table in `finopsflow.duckdb`.

Key responsibilities:
- Aggregates daily and service-level billed and effective cloud spend across providers.
- Computes unit-cost efficiency metrics and rolling spend baselines.
- Flags statistically significant spend spikes as anomalies for cost governance.
"""
import time
import duckdb

DB_PATH = "finopsflow.duckdb"
con = duckdb.connect(DB_PATH)
print("Running FinOps KPIs & Anomaly Detection in DuckDB...\n")

# 1. Business Unit (BU) Showback View
con.execute("""
    CREATE OR REPLACE VIEW kpi_bu_spend AS
    SELECT
        BusinessUnit,
        ROUND(SUM(CASE WHEN ProviderName = 'AWS' THEN BilledCost ELSE 0 END), 2) AS aws_spend_usd,
        ROUND(SUM(CASE WHEN ProviderName = 'Azure' THEN BilledCost ELSE 0 END), 2) AS azure_spend_usd,
        ROUND(SUM(BilledCost), 2) AS total_spend_usd,
        ROUND(SUM(BilledCost) * 100.0 / SUM(SUM(BilledCost)) OVER (), 2) AS share_pct
    FROM focus_billing
    GROUP BY BusinessUnit
    ORDER BY total_spend_usd DESC;
""")

print("--- 1. Business Unit Showback Summary ---")
print(con.execute("SELECT * FROM kpi_bu_spend").df().to_string(index=False))

# 2. Daily Spend + 7-Day Rolling Average View (Window Function)
con.execute("""
    CREATE OR REPLACE VIEW kpi_daily_trends AS
    WITH daily_spend AS (
        SELECT
            ChargePeriodStart,
            BusinessUnit,
            ServiceCategory,
            ROUND(SUM(BilledCost), 2) AS daily_cost_usd
        FROM focus_billing
        GROUP BY 1, 2, 3
    )
    SELECT
        ChargePeriodStart,
        BusinessUnit,
        ServiceCategory,
        daily_cost_usd,
        ROUND(AVG(daily_cost_usd) OVER (
            PARTITION BY BusinessUnit, ServiceCategory
            ORDER BY ChargePeriodStart
            ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
        ), 2) AS baseline_7d_avg
    FROM daily_spend;
""")

# 3. Anomaly Detection View (Flags spikes > 25% above 7-day rolling baseline)
con.execute("""
    CREATE OR REPLACE VIEW kpi_anomalies AS
    SELECT
        ChargePeriodStart AS anomaly_date,
        BusinessUnit,
        ServiceCategory,
        daily_cost_usd,
        baseline_7d_avg,
        ROUND(((daily_cost_usd - baseline_7d_avg) / NULLIF(baseline_7d_avg, 0)) * 100, 1) AS spike_pct
    FROM kpi_daily_trends
    WHERE baseline_7d_avg IS NOT NULL
      AND ((daily_cost_usd - baseline_7d_avg) / NULLIF(baseline_7d_avg, 0)) > 0.25
    ORDER BY spike_pct DESC;
""")

print("\n--- 2. Detected Cost Anomalies (>25% vs 7-Day Rolling Avg) ---")
t0 = time.time()
anomalies_df = con.execute("SELECT * FROM kpi_anomalies").df()
print(anomalies_df.to_string(index=False))
print(f"Anomaly scan time: {(time.time() - t0) * 1000:.1f} ms")

# 4. Top Expensive Cloud Regions (Optimization Opportunity)
print("\n--- 3. Spend by Cloud Provider & Region ---")
regions_df = con.execute("""
    SELECT
        ProviderName,
        RegionId,
        COUNT(*) AS line_items,
        ROUND(SUM(BilledCost), 2) AS total_spend_usd
    FROM focus_billing
    GROUP BY 1, 2
    ORDER BY total_spend_usd DESC
""").df()
print(regions_df.to_string(index=False))

con.close()
print("\nFinOps KPIs & Anomaly Views created successfully in finopsflow.duckdb!")
