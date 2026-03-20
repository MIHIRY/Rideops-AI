{{ config(materialized='view') }}

-- View 2: Year-over-year comparison for the post-launch period.
-- Jan 6-31, 2024 vs Jan 6-31, 2025, matched by day-of-week and hour.
-- Exploratory comparison — shows observed differences, not causal effects.

with trips as (
    select
        ft.*,
        dz.borough,
        dz.zone_name,
        dz.is_congestion_zone
    from {{ ref('fact_trips') }} ft
    inner join {{ ref('dim_zone') }} dz on ft.pickup_location_id = dz.location_id
    where extract(month from ft.pickup_date) = 1
      and extract(day from ft.pickup_date) between 6 and 31
      and ft.data_year in (2024, 2025)
)

select
    data_year,
    borough,
    is_congestion_zone,
    pickup_day_of_week,
    pickup_hour,
    count(*)                          as trip_count,
    avg(fare_amount)                  as avg_fare,
    avg(total_amount)                 as avg_total_amount,
    avg(trip_distance)                as avg_distance,
    avg(trip_duration_minutes)        as avg_duration_minutes,
    avg(tip_amount)                   as avg_tip,
    avg(congestion_surcharge)         as avg_congestion_surcharge,
    avg(coalesce(cbd_congestion_fee, 0)) as avg_cbd_congestion_fee
from trips
group by data_year, borough, is_congestion_zone, pickup_day_of_week, pickup_hour
