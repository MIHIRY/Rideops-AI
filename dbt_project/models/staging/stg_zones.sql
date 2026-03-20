-- Staging model for taxi zone lookup.
-- Snake_case names, add is_manhattan and is_congestion_zone flags.

with source as (
    select * from {{ source('raw', 'raw_zones') }}
),

congestion_zones as (
    select location_id from {{ ref('congestion_zone_locations') }}
)

select
    s.LocationID        as location_id,
    s.Borough           as borough,
    s.Zone              as zone_name,
    s.service_zone,

    -- Manhattan flag
    case when s.Borough = 'Manhattan' then true else false end as is_manhattan,

    -- Congestion zone flag (Manhattan below 60th St)
    case when cz.location_id is not null then true else false end as is_congestion_zone

from source s
left join congestion_zones cz on s.LocationID = cz.location_id
