-- Daily unit-economics mart allocating Shared-Infra EffectiveCost
-- (Compute, Database, and Other separately) across active BUs by DAU share.
-- Full double precision is retained throughout; round only at display time.

WITH daily_bu_direct AS (
    SELECT
        ChargePeriodStart AS activity_date,
        BusinessUnit,
        SUM(CASE WHEN ServiceCategory = 'Compute' THEN EffectiveCost ELSE 0.0 END) AS direct_compute_cost,
        SUM(CASE WHEN ServiceCategory = 'Database' THEN EffectiveCost ELSE 0.0 END) AS direct_database_cost,
        SUM(CASE WHEN ServiceCategory NOT IN ('Compute', 'Database') THEN EffectiveCost ELSE 0.0 END) AS direct_other_cost,
        SUM(CASE WHEN ProviderName = 'AWS' THEN EffectiveCost ELSE 0.0 END) AS aws_direct_cost,
        SUM(CASE WHEN ProviderName = 'Azure' THEN EffectiveCost ELSE 0.0 END) AS azure_direct_cost,
        SUM(EffectiveCost) AS direct_total_cost
    FROM {{ ref('stg_focus_billing') }}
    WHERE BusinessUnit != 'Shared-Infra'
    GROUP BY 1, 2
),

daily_shared_pool AS (
    SELECT
        ChargePeriodStart AS activity_date,
        SUM(CASE WHEN ServiceCategory = 'Compute' THEN EffectiveCost ELSE 0.0 END) AS pool_shared_compute,
        SUM(CASE WHEN ServiceCategory = 'Database' THEN EffectiveCost ELSE 0.0 END) AS pool_shared_database,
        SUM(CASE WHEN ServiceCategory NOT IN ('Compute', 'Database') THEN EffectiveCost ELSE 0.0 END) AS pool_shared_other,
        SUM(EffectiveCost) AS pool_shared_total
    FROM {{ ref('stg_focus_billing') }}
    WHERE BusinessUnit = 'Shared-Infra'
    GROUP BY 1
),

daily_dau_totals AS (
    SELECT
        activity_date,
        SUM(daily_active_users) AS total_platform_dau
    FROM {{ ref('stg_dau_daily') }}
    GROUP BY 1
),

allocated AS (
    SELECT
        d.activity_date,
        d.BusinessUnit,
        d.daily_active_users,
        d.new_users,
        d.total_sessions,
        d.is_weekend,
        dt.total_platform_dau,
        CAST(d.daily_active_users AS DOUBLE) / NULLIF(dt.total_platform_dau, 0) AS dau_share,
        COALESCE(b.aws_direct_cost, 0.0) AS aws_direct_cost,
        COALESCE(b.azure_direct_cost, 0.0) AS azure_direct_cost,
        COALESCE(b.direct_compute_cost, 0.0) AS direct_compute_cost,
        COALESCE(b.direct_database_cost, 0.0) AS direct_database_cost,
        COALESCE(b.direct_other_cost, 0.0) AS direct_other_cost,
        COALESCE(b.direct_total_cost, 0.0) AS direct_total_cost,
        COALESCE(sp.pool_shared_compute, 0.0) * (CAST(d.daily_active_users AS DOUBLE) / NULLIF(dt.total_platform_dau, 0)) AS allocated_shared_compute,
        COALESCE(sp.pool_shared_database, 0.0) * (CAST(d.daily_active_users AS DOUBLE) / NULLIF(dt.total_platform_dau, 0)) AS allocated_shared_database,
        COALESCE(sp.pool_shared_other, 0.0) * (CAST(d.daily_active_users AS DOUBLE) / NULLIF(dt.total_platform_dau, 0)) AS allocated_shared_other,
        COALESCE(sp.pool_shared_total, 0.0) * (CAST(d.daily_active_users AS DOUBLE) / NULLIF(dt.total_platform_dau, 0)) AS allocated_shared_total
    FROM {{ ref('stg_dau_daily') }} AS d
    INNER JOIN daily_dau_totals AS dt
        ON d.activity_date = dt.activity_date
    LEFT JOIN daily_bu_direct AS b
        ON d.activity_date = b.activity_date
       AND d.BusinessUnit = b.BusinessUnit
    LEFT JOIN daily_shared_pool AS sp
        ON d.activity_date = sp.activity_date
)

SELECT
    activity_date,
    BusinessUnit,
    daily_active_users,
    new_users,
    total_sessions,
    is_weekend,
    total_platform_dau,
    dau_share,
    aws_direct_cost,
    azure_direct_cost,
    direct_compute_cost,
    direct_database_cost,
    direct_other_cost,
    direct_total_cost,
    allocated_shared_compute,
    allocated_shared_database,
    allocated_shared_other,
    allocated_shared_total,
    direct_compute_cost + allocated_shared_compute AS total_compute_cost,
    direct_database_cost + allocated_shared_database AS total_database_cost,
    direct_total_cost + allocated_shared_total AS total_fully_loaded_cost,
    direct_total_cost / NULLIF(daily_active_users, 0) AS direct_cost_per_dau,
    allocated_shared_compute / NULLIF(daily_active_users, 0) AS shared_compute_per_dau,
    allocated_shared_database / NULLIF(daily_active_users, 0) AS shared_database_per_dau,
    (direct_total_cost + allocated_shared_total) / NULLIF(daily_active_users, 0) AS fully_loaded_cost_per_dau,
    (direct_total_cost + allocated_shared_total) / NULLIF(total_sessions, 0) AS cost_per_session
FROM allocated