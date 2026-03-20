{{ config(materialized='view') }}

-- View 1: Immediate before/after comparison around congestion pricing launch.
-- Jan 1-4, 2025 (pre-launch) vs Jan 6-14, 2025 (post-launch first 9 days).
-- Exploratory comparison — shows observed differences, not causal effects.

with trips as (
    select
        ft.*,
        dz.borough,
        dz.zone_name,
        dz.is_congestion_zone
    from {{ ref('fact_trips') }} ft
    inner join {{ ref('dim_zone') }} dz on ft.pickup_location_id = dz.location_id
    where ft.data_year = 2025
      and ft.pickup_date between '2025-01-01' and '2025-01-14'
      -- Exclude Jan 5 (launch day itself — transitional)
      and ft.pickup_date != '2025-01-05'
),

labeled as (
    select
        *,
        case
            when pickup_date between '2025-01-01' and '2025-01-04' then 'pre_launch'
            when pickup_date between '2025-01-06' and '2025-01-14' then 'post_launch'
        end as window_type
    from trips
)

select
    window_type,
    borough,
    is_congestion_zone,
    pickup_hour,
    count(*)                          as trip_count,
    avg(fare_amount)                  as avg_fare,
    avg(total_amount)                 as avg_total_amount,
    avg(trip_distance)                as avg_distance,
    avg(trip_duration_minutes)        as avg_duration_minutes,
    avg(tip_amount)                   as avg_tip,
    avg(congestion_surcharge)         as avg_congestion_surcharge,
    avg(cbd_congestion_fee)           as avg_cbd_congestion_fee
from labeled
where window_type is not null
group by window_type, borough, is_congestion_zone, pickup_hour
