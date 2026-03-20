"""Anomaly Detection — Unusual demand spikes and drops."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.utils.db import query

st.title("Anomaly Detection")

# Summary metrics
summary = query("""
    SELECT
        COUNT(*) as total_anomalies,
        SUM(CASE WHEN anomaly_type = 'demand_spike' THEN 1 ELSE 0 END) as spikes,
        SUM(CASE WHEN anomaly_type = 'demand_drop' THEN 1 ELSE 0 END) as drops,
        SUM(CASE WHEN severity = 'severe' THEN 1 ELSE 0 END) as severe,
        SUM(CASE WHEN severity = 'moderate' THEN 1 ELSE 0 END) as moderate,
        SUM(CASE WHEN severity = 'mild' THEN 1 ELSE 0 END) as mild
    FROM demand_anomalies
""")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Anomalies", f"{summary['total_anomalies'].iloc[0]:,}")
col2.metric("Demand Spikes", f"{summary['spikes'].iloc[0]:,}")
col3.metric("Demand Drops", f"{summary['drops'].iloc[0]:,}")
col4.metric("Severe", f"{summary['severe'].iloc[0]:,}")

st.divider()

# Filters
col1, col2 = st.columns(2)
with col1:
    severity_filter = st.multiselect(
        "Severity", ["mild", "moderate", "severe"], default=["moderate", "severe"]
    )
with col2:
    type_filter = st.multiselect(
        "Direction", ["demand_spike", "demand_drop"], default=["demand_spike", "demand_drop"]
    )

sev_list = "', '".join(severity_filter) if severity_filter else "mild', 'moderate', 'severe"
type_list = "', '".join(type_filter) if type_filter else "demand_spike', 'demand_drop"

# Top anomalous zones
st.subheader("Top 10 Zones by Anomaly Count")

top_zones = query(f"""
    SELECT da.zone_id, dz.zone_name, COUNT(*) as anomaly_count,
           SUM(CASE WHEN anomaly_type = 'demand_spike' THEN 1 ELSE 0 END) as spikes,
           SUM(CASE WHEN anomaly_type = 'demand_drop' THEN 1 ELSE 0 END) as drops
    FROM demand_anomalies da
    JOIN dim_zone dz ON dz.location_id = da.zone_id
    WHERE da.severity IN ('{sev_list}')
      AND da.anomaly_type IN ('{type_list}')
    GROUP BY da.zone_id, dz.zone_name
    ORDER BY anomaly_count DESC
    LIMIT 10
""")

fig1 = px.bar(
    top_zones,
    x="zone_name",
    y="anomaly_count",
    color="zone_name",
    title="Top 10 Zones by Anomaly Count",
    labels={"zone_name": "Zone", "anomaly_count": "Anomalies"},
)
fig1.update_layout(template="plotly_white", height=400, showlegend=False, xaxis_tickangle=-45)
st.plotly_chart(fig1, use_container_width=True)

# Severity breakdown
st.subheader("Severity Distribution")

severity_data = query("""
    SELECT severity, COUNT(*) as count
    FROM demand_anomalies
    GROUP BY severity
    ORDER BY CASE severity WHEN 'mild' THEN 1 WHEN 'moderate' THEN 2 WHEN 'severe' THEN 3 END
""")

col1, col2 = st.columns(2)

with col1:
    fig2 = px.bar(
        severity_data,
        x="severity",
        y="count",
        color="severity",
        title="Anomalies by Severity",
        labels={"severity": "Severity", "count": "Count"},
        color_discrete_map={"mild": "#FFA15A", "moderate": "#EF553B", "severe": "#AB63FA"},
    )
    fig2.update_layout(template="plotly_white", height=350, showlegend=False)
    st.plotly_chart(fig2, use_container_width=True)

with col2:
    detection_data = query("""
        SELECT detection_rule, COUNT(*) as count
        FROM demand_anomalies
        GROUP BY detection_rule
        ORDER BY count DESC
    """)
    fig2b = px.pie(
        detection_data,
        names="detection_rule",
        values="count",
        title="Detection Rule Breakdown",
    )
    fig2b.update_layout(template="plotly_white", height=350)
    st.plotly_chart(fig2b, use_container_width=True)

# Daily anomaly count trend
st.subheader("Daily Anomaly Count")

daily = query(f"""
    SELECT CAST(forecast_datetime AS DATE) as date, COUNT(*) as anomalies
    FROM demand_anomalies
    WHERE severity IN ('{sev_list}')
      AND anomaly_type IN ('{type_list}')
    GROUP BY CAST(forecast_datetime AS DATE)
    ORDER BY date
""")

fig3 = px.line(
    daily,
    x="date",
    y="anomalies",
    title="Daily Anomaly Count Over Time",
    labels={"date": "Date", "anomalies": "Anomaly Count"},
)
fig3.update_layout(template="plotly_white", height=400)
st.plotly_chart(fig3, use_container_width=True)

# Anomaly timeline for selected zone
st.subheader("Zone Anomaly Timeline")

zone_list = query("""
    SELECT DISTINCT da.zone_id, dz.zone_name
    FROM demand_anomalies da
    JOIN dim_zone dz ON dz.location_id = da.zone_id
    ORDER BY dz.zone_name
""")
zone_options = {f"{r.zone_name} ({r.zone_id})": r.zone_id for _, r in zone_list.iterrows()}
selected = st.selectbox("Select Zone", list(zone_options.keys()), key="anom_zone")
sel_zone = zone_options[selected]

timeline = query(f"""
    SELECT da.forecast_datetime, da.actual_demand, da.predicted_demand,
           da.anomaly_type, da.severity, da.residual_zscore
    FROM demand_anomalies da
    WHERE da.zone_id = {sel_zone}
      AND da.severity IN ('{sev_list}')
    ORDER BY da.forecast_datetime
    LIMIT 500
""")

if not timeline.empty:
    spikes = timeline[timeline.anomaly_type == "demand_spike"]
    drops = timeline[timeline.anomaly_type == "demand_drop"]

    fig4 = go.Figure()
    fig4.add_trace(
        go.Scatter(
            x=timeline["forecast_datetime"],
            y=timeline["predicted_demand"],
            mode="lines",
            name="Predicted",
            line=dict(color="#636EFA"),
        )
    )
    if not spikes.empty:
        fig4.add_trace(
            go.Scatter(
                x=spikes["forecast_datetime"],
                y=spikes["actual_demand"],
                mode="markers",
                name="Spike",
                marker=dict(color="red", size=8, symbol="triangle-up"),
            )
        )
    if not drops.empty:
        fig4.add_trace(
            go.Scatter(
                x=drops["forecast_datetime"],
                y=drops["actual_demand"],
                mode="markers",
                name="Drop",
                marker=dict(color="blue", size=8, symbol="triangle-down"),
            )
        )
    fig4.update_layout(
        template="plotly_white",
        height=400,
        title=f"Anomalies: {selected}",
        xaxis_title="Date",
        yaxis_title="Demand",
    )
    st.plotly_chart(fig4, use_container_width=True)
else:
    st.info("No anomalies match the selected filters for this zone.")
