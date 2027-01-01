-- Fail if allocated mart totals drift by more than $0.01 from stg_focus_billing.
WITH source_totals AS (
    SELECT
        SUM(EffectiveCost) AS src_total,
        SUM(CASE WHEN BusinessUnit = 'Shared-Infra' AND ServiceCategory = 'Compute' THEN EffectiveCost ELSE 0.0 END) AS src_shared_compute,
        SUM(CASE WHEN BusinessUnit = 'Shared-Infra' AND ServiceCategory = 'Database' THEN EffectiveCost ELSE 0.0 END) AS src_shared_database
    FROM {{ ref('stg_focus_billing') }}
),
mart_totals AS (
    SELECT
        SUM(total_fully_loaded_cost) AS mart_total,
        SUM(allocated_shared_compute) AS mart_shared_compute,
        SUM(allocated_shared_database) AS mart_shared_database
    FROM {{ ref('mart_unit_economics') }}
)
SELECT
    src_total,
    mart_total,
    src_shared_compute,
    mart_shared_compute,
    src_shared_database,
    mart_shared_database
FROM source_totals
CROSS JOIN mart_totals
WHERE ABS(mart_total - src_total) > 0.01
   OR ABS(mart_shared_compute - src_shared_compute) > 0.01
   OR ABS(mart_shared_database - src_shared_database) > 0.01