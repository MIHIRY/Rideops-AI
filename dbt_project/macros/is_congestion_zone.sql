-- Reusable macro to check if a location_id is in the congestion zone.
-- Uses the congestion_zone_locations seed table.

{% macro is_congestion_zone(location_id_column) %}
    {{ location_id_column }} in (select location_id from {{ ref('congestion_zone_locations') }})
{% endmacro %}
