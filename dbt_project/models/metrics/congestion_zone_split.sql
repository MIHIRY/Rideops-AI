{{ config(materialized='view') }}

-- View 3: Congestion-zone vs non-congestion-zone comparison.
-- Three groups: Manhattan congestion zone, Manhattan non-congestion zone (above 60th),
-- outer borough. Difference-in-differences style, labeled exploratory.
-- Shows observed differences, not causal effects.

with trips as (
    select
        ft.*,
        dz.borough,
        dz.is_manhattan,
        dz.is_congestion_zone
    from {{ ref('fact_trips') }} ft
    inner join {{ ref('dim_zone') }} dz on ft.pickup_location_id = dz.location_id
),

classified as (
    select
        *,
        case
            when is_congestion_zone then 'manhattan_congestion_zone'
            when is_manhattan and not is_congestion_zone then 'manhattan_above_60th'
            else 'outer_borough'
        end as zone_group,
        case
            when data_regime = 'pre_policy' then 'pre_policy'
            when data_regime = 'post_policy' then 'post_policy'
            else 'transition'
        end as policy_period
    from trips
)

select
    zone_group,
    policy_period,
    data_year,
    pickup_month,
    pickup_day_of_week,
    pickup_hour,
    is_weekend,
    count(*)                          as trip_count,
    avg(fare_amount)                  as avg_fare,
    avg(total_amount)                 as avg_total_amount,
    avg(trip_distance)                as avg_distance,
    avg(trip_duration_minutes)        as avg_duration_minutes,
    avg(tip_amount)                   as avg_tip,
    avg(congestion_surcharge)         as avg_congestion_surcharge,
    avg(coalesce(cbd_congestion_fee, 0)) as avg_cbd_congestion_fee
from classified
group by zone_group, policy_period, data_year, pickup_month,
         pickup_day_of_week, pickup_hour, is_weekend
