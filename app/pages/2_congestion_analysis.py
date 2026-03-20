"""Congestion Analysis — Exploratory before/after comparisons."""

import plotly.express as px
import streamlit as st

from app.utils.db import query

st.title("Congestion Pricing Analysis")

st.info(
    "This is an **exploratory before/after comparison**, not a causal analysis. "
    "Other factors (seasonality, weather, economic conditions) may contribute to "
    "observed differences. NYC congestion pricing launched January 5, 2025."
)

tab1, tab2, tab3 = st.tabs(
    [
        "Immediate Window",
        "Year-over-Year",
        "Zone Split",
    ]
)

# Tab 1: Immediate Window
with tab1:
    st.subheader("Jan 1-4 vs Jan 6-14, 2025")

    imm = query("""
        SELECT window_type, borough,
               SUM(trip_count) as trips,
               ROUND(AVG(avg_fare), 2) as avg_fare,
               ROUND(AVG(avg_total_amount), 2) as avg_total,
               ROUND(AVG(avg_cbd_congestion_fee), 2) as avg_cbd_fee
        FROM congestion_immediate_window
        WHERE borough NOT IN ('EWR', 'N/A')
        GROUP BY window_type, borough
        ORDER BY borough, window_type
    """)

    fig1 = px.bar(
        imm,
        x="borough",
        y="trips",
        color="window_type",
        barmode="group",
        title="Trip Count by Borough: Pre-Launch vs Post-Launch",
        labels={"borough": "Borough", "trips": "Total Trips", "window_type": "Window"},
    )
    fig1.update_layout(template="plotly_white", height=400)
    st.plotly_chart(fig1, use_container_width=True)

    # Fare comparison
    fig1b = px.bar(
        imm,
        x="borough",
        y="avg_total",
        color="window_type",
        barmode="group",
        title="Avg Total Amount by Borough: Pre-Launch vs Post-Launch",
        labels={"borough": "Borough", "avg_total": "Avg Total ($)", "window_type": "Window"},
    )
    fig1b.update_layout(template="plotly_white", height=400)
    st.plotly_chart(fig1b, use_container_width=True)

# Tab 2: Year-over-Year
with tab2:
    st.subheader("January 6-31: 2024 vs 2025")

    yoy = query("""
        SELECT data_year, borough,
               SUM(trip_count) as trips,
               ROUND(AVG(avg_fare), 2) as avg_fare,
               ROUND(AVG(avg_total_amount), 2) as avg_total,
               ROUND(AVG(avg_cbd_congestion_fee), 2) as avg_cbd_fee
        FROM congestion_yoy_comparison
        WHERE borough NOT IN ('EWR', 'N/A')
        GROUP BY data_year, borough
        ORDER BY borough, data_year
    """)

    fig2 = px.bar(
        yoy,
        x="borough",
        y="trips",
        color="data_year",
        barmode="group",
        title="January Trip Volume: 2024 vs 2025",
        labels={"borough": "Borough", "trips": "Total Trips", "data_year": "Year"},
        color_discrete_map={2024: "#636EFA", 2025: "#EF553B"},
    )
    fig2.update_layout(template="plotly_white", height=400)
    st.plotly_chart(fig2, use_container_width=True)

    fig2b = px.bar(
        yoy,
        x="borough",
        y="avg_cbd_fee",
        color="data_year",
        barmode="group",
        title="Avg CBD Congestion Fee: 2024 vs 2025",
        labels={"borough": "Borough", "avg_cbd_fee": "Avg CBD Fee ($)", "data_year": "Year"},
        color_discrete_map={2024: "#636EFA", 2025: "#EF553B"},
    )
    fig2b.update_layout(template="plotly_white", height=400)
    st.plotly_chart(fig2b, use_container_width=True)

# Tab 3: Zone Split
with tab3:
    st.subheader("Congestion Zone vs Non-Congestion Zone vs Outer Borough")

    zs = query("""
        SELECT zone_group, policy_period,
               SUM(trip_count) as trips,
               ROUND(AVG(avg_fare), 2) as avg_fare,
               ROUND(AVG(avg_total_amount), 2) as avg_total,
               ROUND(AVG(avg_cbd_congestion_fee), 2) as avg_cbd_fee
        FROM congestion_zone_split
        WHERE data_year = 2025
        GROUP BY zone_group, policy_period
        ORDER BY zone_group, policy_period
    """)

    fig3 = px.bar(
        zs,
        x="zone_group",
        y="trips",
        color="policy_period",
        barmode="group",
        title="2025 Trip Volume by Zone Group and Policy Period",
        labels={"zone_group": "Zone Group", "trips": "Total Trips", "policy_period": "Period"},
    )
    fig3.update_layout(template="plotly_white", height=400)
    st.plotly_chart(fig3, use_container_width=True)

    fig3b = px.bar(
        zs,
        x="zone_group",
        y="avg_total",
        color="policy_period",
        barmode="group",
        title="Avg Total Amount by Zone Group and Policy Period",
        labels={
            "zone_group": "Zone Group",
            "avg_total": "Avg Total ($)",
            "policy_period": "Period",
        },
    )
    fig3b.update_layout(template="plotly_white", height=400)
    st.plotly_chart(fig3b, use_container_width=True)
