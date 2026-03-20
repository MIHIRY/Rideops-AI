-- Average trip count by day-of-week and hour from 2024 ONLY.
-- This is the "normal" baseline before congestion pricing.
-- Used for comparing against 2025 actuals to observe changes.

with hourly as (
    select
        pickup_day_of_week,
        pickup_hour,
        pickup_location_id as zone_id,
        is_weekend,
        pickup_date,
        count(*) as trip_count
    from {{ ref('fact_trips') }}
    where data_year = 2024
    group by pickup_day_of_week, pickup_hour, pickup_location_id, is_weekend, pickup_date
)

select
    pickup_day_of_week,
    pickup_hour,
    zone_id,
    is_weekend,
    avg(trip_count)     as avg_trip_count,
    min(trip_count)     as min_trip_count,
    max(trip_count)     as max_trip_count,
    stddev(trip_count)  as stddev_trip_count,
    count(*)            as num_days_observed
from hourly
group by pickup_day_of_week, pickup_hour, zone_id, is_weekend
