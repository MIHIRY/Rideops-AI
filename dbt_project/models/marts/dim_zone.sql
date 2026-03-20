-- Dimension table for taxi zones.
-- One row per zone with borough, name, and congestion zone classification.

select
    {{ dbt_utils.generate_surrogate_key(['location_id']) }} as zone_key,
    location_id,
    borough,
    zone_name,
    service_zone,
    is_manhattan,
    is_congestion_zone
from {{ ref('stg_zones') }}
