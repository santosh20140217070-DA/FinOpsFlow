-- Staging view exposing EffectiveCost alongside BilledCost.
-- Synthetic billing has on-demand usage only (no RIs/Savings Plans),
-- so amortized EffectiveCost equals BilledCost.
SELECT
    ProviderName,
    BillingAccountId,
    ChargePeriodStart,
    ServiceName,
    ServiceCategory,
    RegionId,
    ResourceId,
    ConsumedQuantity,
    BilledCost,
    BilledCost AS EffectiveCost,
    BillingCurrency,
    BusinessUnit
FROM {{ source('finopsflow', 'focus_billing') }}