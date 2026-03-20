-- Union of 2024 and 2025 staging trips with computed columns.
-- This is the single source of truth for all downstream models.

with unioned as (
    select * from {{ ref('stg_trips_2024') }}
    union all
    select * from {{ ref('stg_trips_2025') }}
),

enriched as (
    select
        *,

        -- Trip duration in minutes
        date_diff('minute', pickup_datetime, dropoff_datetime) as trip_duration_minutes,

        -- Time dimensions
        extract(hour from pickup_datetime)      as pickup_hour,
        extract(dow from pickup_datetime)        as pickup_day_of_week,   -- 0=Sun, 6=Sat
        extract(month from pickup_datetime)      as pickup_month,
        extract(year from pickup_datetime)       as pickup_year,
        cast(pickup_datetime as date)            as pickup_date,

        -- Flags
        case
            when extract(dow from pickup_datetime) in (0, 6) then true
            else false
        end as is_weekend,

        -- Congestion pricing launched Jan 5, 2025
        case
            when pickup_datetime >= timestamp '2025-01-05 00:00:00' then true
            else false
        end as is_post_congestion_pricing

    from unioned
)

select * from enriched
