"""
03_focus_normalization.py

Normalizes ingested AWS and Azure billing tables in `finopsflow.duckdb` into a
unified FinOps Open Cost and Usage Specification (FOCUS) analytical schema.

Key responsibilities:
- Maps provider-specific AWS and Azure billing fields to standard FOCUS columns.
- Standardizes ProviderName, BilledCost, EffectiveCost, ServiceCategory, ChargeCategory, and ResourceId.
- Produces a unified multi-cloud table for downstream KPI and anomaly analysis.
"""
import time
import duckdb

DB_PATH = "finopsflow.duckdb"
FOCUS_PARQUET = "data_parquet/focus_billing.parquet"

con = duckdb.connect(DB_PATH)
print("Starting FOCUS 1.0 Normalization in DuckDB...\n")
t0 = time.time()

# 1. Unified FOCUS 1.0 table banayein (AWS CUR + Azure Billing)
con.execute("""
    CREATE OR REPLACE TABLE focus_billing AS

    -- AWS CUR mapped to FOCUS 1.0
    SELECT
        'AWS' AS ProviderName,
        CAST("bill/BillingAccountId" AS VARCHAR) AS BillingAccountId,
        CAST("lineItem/UsageStartDate" AS DATE) AS ChargePeriodStart,
        "lineItem/ProductCode" AS ServiceName,
        CASE "lineItem/ProductCode"
            WHEN 'AmazonEC2' THEN 'Compute'
            WHEN 'AmazonRDS' THEN 'Database'
            WHEN 'AmazonS3' THEN 'Storage'
            WHEN 'AWSLambda' THEN 'Serverless'
            WHEN 'AmazonCloudFront' THEN 'Networking'
            ELSE 'Other'
        END AS ServiceCategory,
        "product/region" AS RegionId,
        "lineItem/ResourceId" AS ResourceId,
        CAST("lineItem/UsageAmount" AS DOUBLE) AS ConsumedQuantity,
        CAST("lineItem/UnblendedCost" AS DOUBLE) AS BilledCost,
        "lineItem/CurrencyCode" AS BillingCurrency,
        "resourceTags/user:BusinessUnit" AS BusinessUnit
    FROM raw_aws_cur

    UNION ALL

    -- Azure Billing mapped to FOCUS 1.0
    SELECT
        'Azure' AS ProviderName,
        CAST(SubscriptionId AS VARCHAR) AS BillingAccountId,
        CAST(Date AS DATE) AS ChargePeriodStart,
        MeterCategory AS ServiceName,
        CASE MeterCategory
            WHEN 'Virtual Machines' THEN 'Compute'
            WHEN 'SQL Database' THEN 'Database'
            WHEN 'Storage' THEN 'Storage'
            WHEN 'Azure Functions' THEN 'Serverless'
            WHEN 'Bandwidth' THEN 'Networking'
            ELSE 'Other'
        END AS ServiceCategory,
        ResourceLocation AS RegionId,
        ResourceId AS ResourceId,
        CAST(Quantity AS DOUBLE) AS ConsumedQuantity,
        CAST(CostInBillingCurrency AS DOUBLE) AS BilledCost,
        BillingCurrencyCode AS BillingCurrency,
        Tags_BusinessUnit AS BusinessUnit
    FROM raw_azure_billing;
""")

# 2. Unified FOCUS table ko Parquet mein export karein (Power BI ke liye)
con.execute(f"""
    COPY focus_billing TO '{FOCUS_PARQUET}' (FORMAT PARQUET, COMPRESSION ZSTD);
""")
print(f"Unified 'focus_billing' table created & exported to {FOCUS_PARQUET} in {time.time() - t0:.2f}s\n")

# 3. Data Quality Check: Row count & NULL verification
qa = con.execute("""
    SELECT
        COUNT(*) AS total_rows,
        SUM(CASE WHEN BilledCost IS NULL THEN 1 ELSE 0 END) AS null_costs,
        SUM(CASE WHEN ChargePeriodStart IS NULL THEN 1 ELSE 0 END) AS null_dates,
        ROUND(SUM(BilledCost), 2) AS total_multicloud_spend_usd
    FROM focus_billing
""").df()
print("--- Data Quality Check ---")
print(qa.to_string(index=False))

# 4. Pehli Unified Multi-Cloud Query (AWS + Azure side-by-side)
print("\n--- Unified Multi-Cloud Spend by Category (FOCUS 1.0) ---")
t1 = time.time()
summary = con.execute("""
    SELECT
        ServiceCategory,
        ROUND(SUM(CASE WHEN ProviderName = 'AWS' THEN BilledCost ELSE 0 END), 2) AS aws_usd,
        ROUND(SUM(CASE WHEN ProviderName = 'Azure' THEN BilledCost ELSE 0 END), 2) AS azure_usd,
        ROUND(SUM(BilledCost), 2) AS total_usd
    FROM focus_billing
    GROUP BY ServiceCategory
    ORDER BY total_usd DESC
""").df()
print(summary.to_string(index=False))
print(f"Query time: {(time.time() - t1) * 1000:.1f} ms")

con.close()
print("\nWeek 2 Normalization Complete!")
