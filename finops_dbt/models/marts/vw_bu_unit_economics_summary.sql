-- Dashboard-ready Business Unit summary using weighted cost-per-DAU ratios
-- (SUM(cost) / SUM(DAU)) to avoid unweighted daily-average distortion.

SELECT
    BusinessUnit,
    COUNT(*) AS active_days,
    SUM(daily_active_users) AS total_dau_days,
    ROUND(AVG(daily_active_users), 0) AS avg_daily_users,
    SUM(total_sessions) AS total_sessions,
    ROUND(SUM(aws_direct_cost), 2) AS aws_direct_cost,
    ROUND(SUM(azure_direct_cost), 2) AS azure_direct_cost,
    ROUND(SUM(direct_compute_cost), 2) AS direct_compute_cost,
    ROUND(SUM(allocated_shared_compute), 2) AS allocated_shared_compute,
    ROUND(SUM(direct_database_cost), 2) AS direct_database_cost,
    ROUND(SUM(allocated_shared_database), 2) AS allocated_shared_database,
    ROUND(SUM(direct_total_cost), 2) AS direct_total_cost,
    ROUND(SUM(allocated_shared_total), 2) AS allocated_shared_total,
    ROUND(SUM(total_fully_loaded_cost), 2) AS total_fully_loaded_cost,
    ROUND(SUM(direct_total_cost) / NULLIF(SUM(daily_active_users), 0), 4) AS direct_cost_per_dau,
    ROUND(SUM(allocated_shared_compute) / NULLIF(SUM(daily_active_users), 0), 4) AS shared_compute_per_dau,
    ROUND(SUM(allocated_shared_database) / NULLIF(SUM(daily_active_users), 0), 4) AS shared_database_per_dau,
    ROUND(SUM(total_fully_loaded_cost) / NULLIF(SUM(daily_active_users), 0), 4) AS fully_loaded_cost_per_dau,
    ROUND(SUM(total_fully_loaded_cost) / NULLIF(SUM(total_sessions), 0), 4) AS cost_per_session
FROM {{ ref('mart_unit_economics') }}
GROUP BY BusinessUnit
ORDER BY total_fully_loaded_cost DESC