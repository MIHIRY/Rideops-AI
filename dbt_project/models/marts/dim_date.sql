-- Date dimension spanning 2024-01-01 to 2025-12-31.
-- Includes day-of-week, weekend flag, holidays (from seed), and congestion analysis windows.

with date_spine as (
    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('2024-01-01' as date)",
        end_date="cast('2025-12-31' as date)"
    ) }}
),

holidays as (
    select cast(holiday_date as date) as holiday_date, holiday_name
    from {{ ref('us_holidays') }}
)

select
    cast(ds.date_day as date) as date_day,
    extract(year from ds.date_day)  as year,
    extract(month from ds.date_day) as month,
    extract(day from ds.date_day)   as day_of_month,
    extract(dow from ds.date_day)   as day_of_week,       -- 0=Sun, 6=Sat
    extract(week from ds.date_day)  as week_of_year,

    case
        when extract(dow from ds.date_day) in (0, 6) then true
        else false
    end as is_weekend,

    case when h.holiday_date is not null then true else false end as is_holiday,
    h.holiday_name,

    -- Congestion pricing launched Jan 5, 2025
    case
        when ds.date_day >= cast('2025-01-05' as date) then true
        else false
    end as is_post_congestion_pricing,

    -- Analysis windows for congestion study
    case
        when ds.date_day >= cast('2024-01-01' as date) and ds.date_day < cast('2025-01-01' as date)
            then 'baseline_2024'
        when ds.date_day >= cast('2025-01-01' as date) and ds.date_day < cast('2025-01-05' as date)
            then 'pre_launch'
        when ds.date_day >= cast('2025-01-05' as date) and ds.date_day < cast('2025-01-12' as date)
            then 'post_launch_week1'
        when ds.date_day >= cast('2025-01-12' as date) and ds.date_day < cast('2025-01-19' as date)
            then 'post_launch_week2'
        else 'steady_state'
    end as congestion_analysis_window

from date_spine ds
left join holidays h on cast(ds.date_day as date) = h.holiday_date
