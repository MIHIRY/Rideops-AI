"""Dashboard — KPIs and borough demand trends."""

import plotly.express as px
import streamlit as st

from app.utils.db import query

st.title("Dashboard")

# KPIs
kpi_data = query("""
    SELECT
        data_year,
        SUM(trip_count) as total_trips,
        ROUND(AVG(trip_count), 1) as avg_hourly,
        ROUND(AVG(avg_fare), 2) as avg_fare
    FROM hourly_zone_demand
    GROUP BY data_year
    ORDER BY data_year
""")

col1, col2, col3, col4 = st.columns(4)

trips_2025 = kpi_data[kpi_data.data_year == 2025]["total_trips"].iloc[0]
trips_2024 = kpi_data[kpi_data.data_year == 2024]["total_trips"].iloc[0]
fare_2025 = kpi_data[kpi_data.data_year == 2025]["avg_fare"].iloc[0]
fare_2024 = kpi_data[kpi_data.data_year == 2024]["avg_fare"].iloc[0]

pct_change = (trips_2025 / trips_2024 - 1) * 100
col1.metric("Total Trips (2025)", f"{trips_2025:,.0f}", f"{pct_change:+.1f}% vs 2024")
col2.metric("Total Trips (2024)", f"{trips_2024:,.0f}")
col3.metric("Avg Fare (2025)", f"${fare_2025:.2f}", f"${fare_2025 - fare_2024:+.2f} vs 2024")

top_zone = query("""
    SELECT dz.zone_name, SUM(h.trip_count) as total
    FROM hourly_zone_demand h
    JOIN dim_zone dz ON dz.location_id = h.zone_id
    WHERE h.data_year = 2025
    GROUP BY dz.zone_name
    ORDER BY total DESC
    LIMIT 1
""")
col4.metric("Top Zone (2025)", top_zone["zone_name"].iloc[0])

st.divider()

# Daily demand by borough
st.subheader("Daily Demand by Borough")

borough_daily = query("""
    SELECT pickup_date, borough, SUM(trip_count) as trips
    FROM daily_borough_demand
    WHERE borough NOT IN ('EWR', 'N/A')
    GROUP BY pickup_date, borough
    ORDER BY pickup_date
""")

fig1 = px.line(
    borough_daily,
    x="pickup_date",
    y="trips",
    color="borough",
    title="Daily Trip Count by Borough",
    labels={"pickup_date": "Date", "trips": "Trips", "borough": "Borough"},
)
fig1.update_layout(template="plotly_white", height=450)
st.plotly_chart(fig1, use_container_width=True)

# 2024 vs 2025 monthly overlay
st.subheader("2024 vs 2025 Monthly Comparison")

monthly = query("""
    SELECT
        data_year,
        EXTRACT(MONTH FROM pickup_date) as month,
        SUM(trip_count) as trips
    FROM daily_borough_demand
    GROUP BY data_year, EXTRACT(MONTH FROM pickup_date)
    ORDER BY month
""")

fig2 = px.bar(
    monthly,
    x="month",
    y="trips",
    color="data_year",
    barmode="group",
    title="Monthly Trip Volume: 2024 vs 2025",
    labels={"month": "Month", "trips": "Total Trips", "data_year": "Year"},
    color_discrete_map={2024: "#636EFA", 2025: "#EF553B"},
)
fig2.update_layout(template="plotly_white", height=400)
fig2.update_xaxes(dtick=1)
st.plotly_chart(fig2, use_container_width=True)
