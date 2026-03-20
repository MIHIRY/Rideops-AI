"""Spatial — NYC taxi zone choropleth heatmaps."""

import json
from pathlib import Path

import plotly.express as px
import streamlit as st

from app.utils.db import query

st.title("Spatial Analysis")

GEOJSON_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "taxi_zones.geojson"

if not GEOJSON_PATH.exists():
    st.error(
        "Taxi zone GeoJSON not found. Run `python scripts/run.py setup` or "
        "`python scripts/download_geojson.py` to download it."
    )
    st.stop()


@st.cache_data
def load_geojson():
    with open(GEOJSON_PATH, encoding="utf-8") as f:
        return json.load(f)


geojson = load_geojson()

# Controls
col1, col2, col3 = st.columns(3)
with col1:
    year = st.selectbox("Year", [2025, 2024])
with col2:
    hour = st.slider("Hour of Day", 0, 23, 14)
with col3:
    day_type = st.selectbox("Day Type", ["All", "Weekday", "Weekend"])

day_filter = ""
if day_type == "Weekday":
    day_filter = "AND is_weekend = false"
elif day_type == "Weekend":
    day_filter = "AND is_weekend = true"

# Demand by zone at selected hour
st.subheader(f"Demand Heatmap — {year}, Hour {hour}:00")

demand = query(f"""
    SELECT zone_id as location_id, ROUND(AVG(trip_count), 1) as avg_demand
    FROM hourly_zone_demand
    WHERE data_year = {year}
      AND pickup_hour = {hour}
      {day_filter}
    GROUP BY zone_id
    ORDER BY avg_demand DESC
""")

fig1 = px.choropleth_mapbox(
    demand,
    geojson=geojson,
    locations="location_id",
    featureidkey="properties.location_id",
    color="avg_demand",
    color_continuous_scale="YlOrRd",
    mapbox_style="carto-positron",
    center={"lat": 40.7128, "lon": -73.95},
    zoom=10,
    opacity=0.7,
    title=f"Avg Hourly Demand by Zone ({year}, {hour}:00, {day_type})",
    labels={"avg_demand": "Avg Trips/Hour", "location_id": "Zone ID"},
)
fig1.update_layout(height=600, margin={"r": 0, "t": 40, "l": 0, "b": 0})
st.plotly_chart(fig1, use_container_width=True)

# Pre vs Post congestion pricing comparison
st.divider()
st.subheader("Demand Change: Pre vs Post Congestion Pricing")

change = query(f"""
    WITH pre AS (
        SELECT zone_id, AVG(trip_count) as avg_pre
        FROM hourly_zone_demand
        WHERE data_regime = 'pre_policy'
          AND pickup_hour = {hour}
          {day_filter}
        GROUP BY zone_id
    ),
    post AS (
        SELECT zone_id, AVG(trip_count) as avg_post
        FROM hourly_zone_demand
        WHERE data_regime = 'post_policy'
          AND pickup_hour = {hour}
          {day_filter}
        GROUP BY zone_id
    )
    SELECT p.zone_id as location_id,
           ROUND(post.avg_post - p.avg_pre, 1) as demand_change,
           ROUND((post.avg_post - p.avg_pre) / NULLIF(p.avg_pre, 0) * 100, 1) as pct_change
    FROM pre p
    JOIN post ON p.zone_id = post.zone_id
""")

fig2 = px.choropleth_mapbox(
    change,
    geojson=geojson,
    locations="location_id",
    featureidkey="properties.location_id",
    color="pct_change",
    color_continuous_scale="RdBu",
    range_color=[-30, 30],
    color_continuous_midpoint=0,
    mapbox_style="carto-positron",
    center={"lat": 40.7128, "lon": -73.95},
    zoom=10,
    opacity=0.7,
    title=f"Demand Change: Pre-Policy vs Post-Policy (Hour {hour}:00)",
    labels={"pct_change": "Change %", "location_id": "Zone ID"},
)
fig2.update_layout(height=600, margin={"r": 0, "t": 40, "l": 0, "b": 0})
st.plotly_chart(fig2, use_container_width=True)

st.caption(
    "Blue = demand decreased post-policy, Red = demand increased. "
    "This is an exploratory comparison — other factors may contribute."
)
