-- Fail on duplicate (activity_date, BusinessUnit) grain, row mismatch vs stg_dau_daily, or invalid ratios.
WITH dupes AS (
    SELECT activity_date, BusinessUnit
    FROM {{ ref('mart_unit_economics') }}
    GROUP BY activity_date, BusinessUnit
    HAVING COUNT(*) > 1
),
row_check AS (
    SELECT
        (SELECT COUNT(*) FROM {{ ref('stg_dau_daily') }}) AS dau_rows,
        (SELECT COUNT(*) FROM {{ ref('mart_unit_economics') }}) AS mart_rows
),
bad_metrics AS (
    SELECT activity_date, BusinessUnit
    FROM {{ ref('mart_unit_economics') }}
    WHERE fully_loaded_cost_per_dau IS NULL
       OR fully_loaded_cost_per_dau <= 0
       OR dau_share <= 0
       OR dau_share > 1.0
)
SELECT 'duplicate_grain' AS issue, CAST(activity_date AS VARCHAR) || ':' || BusinessUnit AS detail FROM dupes
UNION ALL
SELECT 'row_count_mismatch' AS issue, CAST(dau_rows AS VARCHAR) || ' vs ' || CAST(mart_rows AS VARCHAR) AS detail FROM row_check WHERE dau_rows != mart_rows
UNION ALL
SELECT 'bad_unit_cost_or_share' AS issue, CAST(activity_date AS VARCHAR) || ':' || BusinessUnit AS detail FROM bad_metrics