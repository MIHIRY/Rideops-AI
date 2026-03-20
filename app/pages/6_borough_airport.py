"""Borough & Airport — Borough trends, JFK vs LaGuardia."""

import plotly.express as px
import streamlit as st

from app.utils.db import query

st.title("Borough & Airport Analysis")

# Borough daily trend
st.subheader("Daily Demand by Borough")

year = st.selectbox("Year", [2025, 2024])

borough_daily = query(f"""
    SELECT pickup_date, borough, trip_count as trips
    FROM daily_borough_demand
    WHERE data_year = {year}
      AND borough NOT IN ('EWR', 'N/A')
    ORDER BY pickup_date
""")

fig1 = px.line(
    borough_daily,
    x="pickup_date",
    y="trips",
    color="borough",
    title=f"Daily Trips by Borough ({year})",
    labels={"pickup_date": "Date", "trips": "Trips", "borough": "Borough"},
)
fig1.update_layout(template="plotly_white", height=450)
st.plotly_chart(fig1, use_container_width=True)

# Borough stacked area
st.subheader("Borough Share Over Time")

weekly = query(f"""
    SELECT DATE_TRUNC('week', pickup_date) as week, borough,
           SUM(trip_count) as trips
    FROM daily_borough_demand
    WHERE data_year = {year}
      AND borough NOT IN ('EWR', 'N/A')
    GROUP BY DATE_TRUNC('week', pickup_date), borough
    ORDER BY week
""")

fig2 = px.area(
    weekly,
    x="week",
    y="trips",
    color="borough",
    title=f"Weekly Trip Share by Borough ({year})",
    labels={"week": "Week", "trips": "Trips", "borough": "Borough"},
)
fig2.update_layout(template="plotly_white", height=450)
st.plotly_chart(fig2, use_container_width=True)

st.divider()

# Airport comparison
st.subheader("JFK vs LaGuardia")

airport = query(f"""
    SELECT pickup_date, airport, direction, trip_count as trips,
           avg_fare, avg_total_amount, avg_tip
    FROM airport_trip_summary
    WHERE data_year = {year}
    ORDER BY pickup_date
""")

pickups = airport[airport.direction == "pickup"]

fig3 = px.line(
    pickups,
    x="pickup_date",
    y="trips",
    color="airport",
    title=f"Daily Airport Pickups ({year})",
    labels={"pickup_date": "Date", "trips": "Trips", "airport": "Airport"},
)
fig3.update_layout(template="plotly_white", height=400)
st.plotly_chart(fig3, use_container_width=True)

# Airport fare comparison
col1, col2 = st.columns(2)

airport_avg = query(f"""
    SELECT airport, direction,
           ROUND(AVG(avg_fare), 2) as avg_fare,
           ROUND(AVG(avg_total_amount), 2) as avg_total,
           ROUND(AVG(avg_tip), 2) as avg_tip,
           ROUND(SUM(trip_count), 0) as total_trips
    FROM airport_trip_summary
    WHERE data_year = {year}
    GROUP BY airport, direction
    ORDER BY airport, direction
""")

with col1:
    pickups_avg = airport_avg[airport_avg.direction == "pickup"]
    fig4 = px.bar(
        pickups_avg,
        x="airport",
        y=["avg_fare", "avg_tip"],
        barmode="group",
        title="Avg Fare & Tip (Pickups)",
        labels={"value": "Amount ($)", "airport": "Airport"},
    )
    fig4.update_layout(template="plotly_white", height=350)
    st.plotly_chart(fig4, use_container_width=True)

with col2:
    fig5 = px.pie(
        pickups_avg,
        names="airport",
        values="total_trips",
        title="Airport Pickup Share",
    )
    fig5.update_layout(template="plotly_white", height=350)
    st.plotly_chart(fig5, use_container_width=True)
