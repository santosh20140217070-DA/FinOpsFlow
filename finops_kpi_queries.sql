-- ============================================================================
-- finops_kpi_queries.sql
-- Read-only FinOps analytical and KPI queries for finopsflow.duckdb
-- Covers provider share, BU splits, unit costs, trends, and spend anomalies.
-- ============================================================================

-- 1. Multi-cloud spend summary and share by provider
WITH provider_totals AS (
    SELECT
        ProviderName,
        COUNT(*) AS line_items,
        SUM(BilledCost) AS total_spend
    FROM focus_billing
    GROUP BY ProviderName
)
SELECT
    ProviderName,
    line_items,
    ROUND(total_spend, 2) AS total_spend_usd,
    ROUND(100.0 * total_spend / NULLIF(SUM(total_spend) OVER (), 0), 2) AS share_pct
FROM provider_totals
ORDER BY total_spend_usd DESC;

-- 2. Business unit spend breakdown and AWS vs. Azure split
SELECT
    BusinessUnit,
    ROUND(aws_spend_usd, 2) AS aws_spend_usd,
    ROUND(azure_spend_usd, 2) AS azure_spend_usd,
    ROUND(total_spend_usd, 2) AS total_spend_usd,
    ROUND(share_pct, 2) AS share_pct,
    ROUND(100.0 * aws_spend_usd / NULLIF(total_spend_usd, 0), 2) AS aws_share_pct,
    ROUND(100.0 * azure_spend_usd / NULLIF(total_spend_usd, 0), 2) AS azure_share_pct
FROM kpi_bu_spend
ORDER BY total_spend_usd DESC;

-- 3. Service category spend and effective unit cost by provider
SELECT
    ProviderName,
    ServiceCategory,
    COUNT(*) AS line_items,
    ROUND(SUM(ConsumedQuantity), 2) AS total_quantity,
    ROUND(SUM(BilledCost), 2) AS total_spend_usd,
    ROUND(SUM(BilledCost) / NULLIF(SUM(ConsumedQuantity), 0), 4) AS effective_unit_cost_usd
FROM focus_billing
GROUP BY ProviderName, ServiceCategory
ORDER BY total_spend_usd DESC;

-- 4. Top 10 highest-spend cloud services
SELECT
    ProviderName,
    ServiceName,
    ServiceCategory,
    COUNT(*) AS line_items,
    ROUND(SUM(BilledCost), 2) AS total_spend_usd
FROM focus_billing
GROUP BY ProviderName, ServiceName, ServiceCategory
ORDER BY total_spend_usd DESC
LIMIT 10;

-- 5. Monthly billed spend trend by provider
SELECT
    CAST(DATE_TRUNC('month', ChargePeriodStart) AS DATE) AS billing_month,
    ProviderName,
    ROUND(SUM(BilledCost), 2) AS monthly_spend_usd
FROM focus_billing
GROUP BY 1, 2
ORDER BY 1, 2;

-- 6. Top 10 daily spend surges vs. 7-day rolling baseline
SELECT
    ChargePeriodStart,
    BusinessUnit,
    ServiceCategory,
    ROUND(daily_cost_usd, 2) AS daily_cost_usd,
    ROUND(baseline_7d_avg, 2) AS baseline_7d_avg,
    ROUND(100.0 * (daily_cost_usd - baseline_7d_avg) / NULLIF(baseline_7d_avg, 0), 2) AS pct_vs_baseline
FROM kpi_daily_trends
WHERE baseline_7d_avg IS NOT NULL AND baseline_7d_avg > 0
ORDER BY pct_vs_baseline DESC
LIMIT 10;

-- 7. Detailed view of all flagged spend anomalies with excess cost
SELECT
    anomaly_date,
    BusinessUnit,
    ServiceCategory,
    ROUND(daily_cost_usd, 2) AS daily_cost_usd,
    ROUND(baseline_7d_avg, 2) AS baseline_7d_avg,
    ROUND(daily_cost_usd - baseline_7d_avg, 2) AS excess_spend_usd,
    ROUND(spike_pct, 2) AS spike_pct
FROM kpi_anomalies
ORDER BY spike_pct DESC, anomaly_date;
