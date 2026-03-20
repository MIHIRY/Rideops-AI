-- Staging model for 2024 yellow taxi trips.
-- Snake_case columns, add explicit zero for cbd_congestion_fee (did not exist in 2024),
-- filter garbage dates and invalid records.

with source as (
    select * from {{ source('raw', 'raw_trips_2024') }}
)

select
    VendorID                    as vendor_id,
    tpep_pickup_datetime        as pickup_datetime,
    tpep_dropoff_datetime       as dropoff_datetime,
    passenger_count,
    trip_distance,
    RatecodeID                  as rate_code_id,
    store_and_fwd_flag,
    PULocationID                as pickup_location_id,
    DOLocationID                as dropoff_location_id,
    payment_type,
    fare_amount,
    extra,
    mta_tax,
    tip_amount,
    tolls_amount,
    improvement_surcharge,
    total_amount,
    congestion_surcharge,
    Airport_fee                 as airport_fee,
    cast(null as double)        as cbd_congestion_fee,
    2024                        as data_year

from source
where
    -- Filter to actual 2024 dates only (raw data has garbage dates)
    tpep_pickup_datetime >= '2024-01-01'
    and tpep_pickup_datetime < '2025-01-01'
    -- Remove invalid records
    and trip_distance >= 0
    and PULocationID is not null
    and DOLocationID is not null
    and PULocationID between 1 and 265
    and DOLocationID between 1 and 265
