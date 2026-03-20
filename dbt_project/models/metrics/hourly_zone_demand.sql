-- Hourly trip count by zone and date.
-- Core table for forecasting models. Both years, flagged by data_year and data_regime.
-- Includes timestamp_hour for ML libraries that expect a single datetime column.

select
    pickup_date,
    pickup_hour,
    -- Single timestamp for ML consumption
    cast(pickup_date as timestamp) + interval (pickup_hour) hour as timestamp_hour,
    pickup_location_id as zone_id,
    data_year,
    data_regime,
    is_weekend,
    is_post_congestion_pricing,
    count(*)                          as trip_count,
    avg(fare_amount)                  as avg_fare,
    avg(trip_distance)                as avg_distance,
    avg(trip_duration_minutes)        as avg_duration_minutes
from {{ ref('fact_trips') }}
group by pickup_date, pickup_hour, pickup_location_id,
         data_year, data_regime, is_weekend, is_post_congestion_pricing
