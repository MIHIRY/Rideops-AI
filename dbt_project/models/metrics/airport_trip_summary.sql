-- Daily metrics for JFK (zone 132) and LaGuardia (zone 138) trips.
-- Each trip counted once: classified by pickup location first, then dropoff.
-- A trip from JFK to LGA is counted as JFK/from_airport only.

with pickup_airport as (
    select
        pickup_date,
        data_year,
        data_regime,
        is_weekend,
        fare_amount,
        total_amount,
        trip_distance,
        trip_duration_minutes,
        tip_amount,
        airport_fee,
        case when pickup_location_id = 132 then 'JFK' else 'LGA' end as airport,
        'from_airport' as direction
    from {{ ref('fact_trips') }}
    where pickup_location_id in (132, 138)
),

dropoff_airport as (
    select
        pickup_date,
        data_year,
        data_regime,
        is_weekend,
        fare_amount,
        total_amount,
        trip_distance,
        trip_duration_minutes,
        tip_amount,
        airport_fee,
        case when dropoff_location_id = 132 then 'JFK' else 'LGA' end as airport,
        'to_airport' as direction
    from {{ ref('fact_trips') }}
    where dropoff_location_id in (132, 138)
      -- Exclude trips already counted as pickup-from-airport
      and pickup_location_id not in (132, 138)
),

combined as (
    select * from pickup_airport
    union all
    select * from dropoff_airport
)

select
    pickup_date,
    airport,
    direction,
    data_year,
    data_regime,
    is_weekend,
    count(*)                          as trip_count,
    avg(fare_amount)                  as avg_fare,
    avg(total_amount)                 as avg_total_amount,
    avg(trip_distance)                as avg_distance,
    avg(trip_duration_minutes)        as avg_duration_minutes,
    avg(tip_amount)                   as avg_tip,
    avg(airport_fee)                  as avg_airport_fee
from combined
group by pickup_date, airport, direction, data_year, data_regime, is_weekend
