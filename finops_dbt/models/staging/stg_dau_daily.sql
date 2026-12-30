SELECT
    activity_date,
    BusinessUnit,
    daily_active_users,
    new_users,
    total_sessions,
    is_weekend
FROM {{ source('finopsflow', 'raw_dau_daily') }}