-- Fact table for taxi trips.
-- Surrogate key, foreign keys to dimensions, data regime classification.
-- Explicit column list — no SELECT * from staging.

select
    {{ dbt_utils.generate_surrogate_key([
        'vendor_id',
        'pickup_datetime',
        'dropoff_datetime',
        'pickup_location_id',
        'dropoff_location_id'
    ]) }} as trip_id,

    -- Foreign keys
    pickup_location_id,
    dropoff_location_id,
    pickup_date,

    -- Time dimensions (denormalized for query performance)
    pickup_datetime,
    dropoff_datetime,
    pickup_hour,
    pickup_day_of_week,
    pickup_month,
    pickup_year,
    data_year,

    -- Trip attributes
    vendor_id,
    passenger_count,
    trip_distance,
    trip_duration_minutes,
    rate_code_id,
    store_and_fwd_flag,
    payment_type,

    -- Financials
    fare_amount,
    extra,
    mta_tax,
    tip_amount,
    tolls_amount,
    improvement_surcharge,
    congestion_surcharge,
    airport_fee,
    cbd_congestion_fee,
    total_amount,

    -- Flags
    is_weekend,
    is_post_congestion_pricing,

    -- Data regime for analysis segmentation
    case
        when data_year = 2024 then 'pre_policy'
        when data_year = 2025 and pickup_datetime < timestamp '2025-01-05' then 'transition'
        when data_year = 2025 and pickup_datetime >= timestamp '2025-01-05' then 'post_policy'
    end as data_regime

from {{ ref('stg_trips_unioned') }}
