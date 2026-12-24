-- ============================================================================
-- finops_checks.sql
-- Read-only data quality and reconciliation checks for finopsflow.duckdb
-- Covers raw AWS/Azure tables, normalized focus_billing, and KPI outputs.
-- ============================================================================

-- 1. Row counts across all raw, normalized FOCUS, and KPI tables
SELECT 'raw_aws_cur' AS table_name, COUNT(*) AS row_count FROM raw_aws_cur
UNION ALL
SELECT 'raw_azure_billing', COUNT(*) FROM raw_azure_billing
UNION ALL
SELECT 'focus_billing', COUNT(*) FROM focus_billing
UNION ALL
SELECT 'kpi_daily_trends', COUNT(*) FROM kpi_daily_trends
UNION ALL
SELECT 'kpi_bu_spend', COUNT(*) FROM kpi_bu_spend
UNION ALL
SELECT 'kpi_anomalies', COUNT(*) FROM kpi_anomalies;

-- 2. Null checks across all focus_billing columns
SELECT
    SUM(CASE WHEN ProviderName IS NULL THEN 1 ELSE 0 END) AS null_provider,
    SUM(CASE WHEN BillingAccountId IS NULL THEN 1 ELSE 0 END) AS null_account,
    SUM(CASE WHEN ChargePeriodStart IS NULL THEN 1 ELSE 0 END) AS null_date,
    SUM(CASE WHEN ServiceName IS NULL THEN 1 ELSE 0 END) AS null_service_name,
    SUM(CASE WHEN ServiceCategory IS NULL THEN 1 ELSE 0 END) AS null_service_category,
    SUM(CASE WHEN RegionId IS NULL THEN 1 ELSE 0 END) AS null_region,
    SUM(CASE WHEN ResourceId IS NULL THEN 1 ELSE 0 END) AS null_resource_id,
    SUM(CASE WHEN ConsumedQuantity IS NULL THEN 1 ELSE 0 END) AS null_quantity,
    SUM(CASE WHEN BilledCost IS NULL THEN 1 ELSE 0 END) AS null_billed_cost,
    SUM(CASE WHEN BillingCurrency IS NULL THEN 1 ELSE 0 END) AS null_currency,
    SUM(CASE WHEN BusinessUnit IS NULL THEN 1 ELSE 0 END) AS null_business_unit
FROM focus_billing;

-- 3. Raw AWS and Azure vs. normalized focus_billing row and spend totals
SELECT
    'raw_aws_cur' AS layer,
    COUNT(*) AS row_count,
    ROUND(SUM("lineItem/UnblendedCost"), 2) AS total_cost
FROM raw_aws_cur
UNION ALL
SELECT
    'raw_azure_billing',
    COUNT(*),
    ROUND(SUM(CostInBillingCurrency), 2)
FROM raw_azure_billing
UNION ALL
SELECT
    'focus_billing (' || ProviderName || ')',
    COUNT(*),
    ROUND(SUM(BilledCost), 2)
FROM focus_billing
GROUP BY ProviderName;

-- 4. Cost sanity check (negative/zero spend) and currency distribution
SELECT
    BillingCurrency,
    COUNT(*) AS row_count,
    SUM(CASE WHEN BilledCost < 0 THEN 1 ELSE 0 END) AS negative_cost_rows,
    SUM(CASE WHEN BilledCost = 0 THEN 1 ELSE 0 END) AS zero_cost_rows,
    ROUND(MIN(BilledCost), 2) AS min_cost,
    ROUND(MAX(BilledCost), 2) AS max_cost
FROM focus_billing
GROUP BY BillingCurrency
ORDER BY BillingCurrency;

-- 5. Date coverage across focus_billing and kpi_daily_trends
SELECT
    'focus_billing' AS table_name,
    MIN(ChargePeriodStart) AS min_date,
    MAX(ChargePeriodStart) AS max_date,
    COUNT(DISTINCT ChargePeriodStart) AS distinct_days
FROM focus_billing
UNION ALL
SELECT
    'kpi_daily_trends',
    MIN(ChargePeriodStart),
    MAX(ChargePeriodStart),
    COUNT(DISTINCT ChargePeriodStart)
FROM kpi_daily_trends;

-- 6. Business unit KPI spend reconciliation and share percentage total
SELECT
    ROUND(SUM(aws_spend_usd), 2) AS total_aws_usd,
    ROUND(SUM(azure_spend_usd), 2) AS total_azure_usd,
    ROUND(SUM(total_spend_usd), 2) AS total_combined_usd,
    ROUND(SUM(aws_spend_usd + azure_spend_usd - total_spend_usd), 4) AS spend_diff,
    ROUND(SUM(share_pct), 2) AS total_share_pct
FROM kpi_bu_spend;

-- 7. Anomaly table summary (count, date span, spike percentage range)
SELECT
    COUNT(*) AS anomaly_count,
    MIN(anomaly_date) AS first_anomaly_date,
    MAX(anomaly_date) AS last_anomaly_date,
    ROUND(MIN(spike_pct), 2) AS min_spike_pct,
    ROUND(MAX(spike_pct), 2) AS max_spike_pct
FROM kpi_anomalies;
