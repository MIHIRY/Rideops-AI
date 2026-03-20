-- Staging model for 2025 yellow taxi trips.
-- Snake_case columns, include cbd_congestion_fee as-is,
-- filter garbage dates and invalid records.

with source as (
    select * from {{ source('raw', 'raw_trips_2025') }}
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
    cbd_congestion_fee,
    2025                        as data_year

from source
where
    -- Filter to actual 2025 dates only
    tpep_pickup_datetime >= '2025-01-01'
    and tpep_pickup_datetime < '2026-01-01'
    -- Remove invalid records
    and trip_distance >= 0
    and PULocationID is not null
    and DOLocationID is not null
    and PULocationID between 1 and 265
    and DOLocationID between 1 and 265
