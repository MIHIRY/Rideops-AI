-- Daily trip aggregation by borough.
-- Includes data_year for year-over-year comparison.

select
    ft.pickup_date,
    dz.borough,
    ft.data_year,
    ft.data_regime,
    ft.is_weekend,
    count(*)                          as trip_count,
    avg(ft.fare_amount)               as avg_fare,
    avg(ft.total_amount)              as avg_total_amount,
    avg(ft.trip_distance)             as avg_distance,
    avg(ft.trip_duration_minutes)     as avg_duration_minutes,
    sum(ft.total_amount)              as total_revenue,
    avg(coalesce(ft.cbd_congestion_fee, 0)) as avg_cbd_congestion_fee
from {{ ref('fact_trips') }} ft
inner join {{ ref('dim_zone') }} dz on ft.pickup_location_id = dz.location_id
group by ft.pickup_date, dz.borough, ft.data_year, ft.data_regime, ft.is_weekend
