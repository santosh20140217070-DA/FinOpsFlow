-- Fail if any staging billing row has null, non-positive, or mismatched EffectiveCost vs BilledCost.
SELECT
    ProviderName,
    ResourceId,
    BilledCost,
    EffectiveCost
FROM {{ ref('stg_focus_billing') }}
WHERE EffectiveCost IS NULL
   OR EffectiveCost <= 0
   OR ABS(EffectiveCost - BilledCost) > 1e-6