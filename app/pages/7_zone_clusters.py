"""Zone Clusters — Demand archetype profiles."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.utils.db import query

st.title("Zone Demand Archetypes")

# Cluster summary
clusters = query("""
    SELECT cluster_id, archetype, COUNT(*) as zone_count,
           ROUND(AVG(mean_demand), 1) as avg_demand,
           ROUND(AVG(weekend_weekday_ratio), 2) as ww_ratio
    FROM zone_clusters
    GROUP BY cluster_id, archetype
    ORDER BY cluster_id
""")

# Summary metrics
cols = st.columns(len(clusters))
for i, (_, row) in enumerate(clusters.iterrows()):
    with cols[i]:
        st.metric(
            row["archetype"].replace("_", " ").title(),
            f"{row['zone_count']} zones",
            f"Avg {row['avg_demand']:.0f} trips/hr",
        )

st.divider()

# Hourly demand curves by cluster
st.subheader("Hourly Demand Profiles")

profiles = query("""
    SELECT archetype,
           AVG(hour_0) as h0, AVG(hour_1) as h1, AVG(hour_2) as h2,
           AVG(hour_3) as h3, AVG(hour_4) as h4, AVG(hour_5) as h5,
           AVG(hour_6) as h6, AVG(hour_7) as h7, AVG(hour_8) as h8,
           AVG(hour_9) as h9, AVG(hour_10) as h10, AVG(hour_11) as h11,
           AVG(hour_12) as h12, AVG(hour_13) as h13, AVG(hour_14) as h14,
           AVG(hour_15) as h15, AVG(hour_16) as h16, AVG(hour_17) as h17,
           AVG(hour_18) as h18, AVG(hour_19) as h19, AVG(hour_20) as h20,
           AVG(hour_21) as h21, AVG(hour_22) as h22, AVG(hour_23) as h23
    FROM zone_clusters
    GROUP BY archetype
""")

fig1 = go.Figure()
colors = {
    "high_volume_hub": "#636EFA",
    "steady_commercial": "#00CC96",
    "nightlife_entertainment": "#EF553B",
}

for _, row in profiles.iterrows():
    archetype = row["archetype"]
    hours = list(range(24))
    values = [row[f"h{h}"] for h in hours]
    fig1.add_trace(
        go.Scatter(
            x=hours,
            y=values,
            mode="lines+markers",
            name=archetype.replace("_", " ").title(),
            line=dict(color=colors.get(archetype, "#888"), width=2),
        )
    )

fig1.update_layout(
    template="plotly_white",
    height=450,
    title="Average Hourly Demand by Archetype",
    xaxis_title="Hour of Day",
    yaxis_title="Avg Trips/Hour",
    xaxis=dict(dtick=2),
)
st.plotly_chart(fig1, use_container_width=True)

# Cluster size bar
col1, col2 = st.columns(2)

with col1:
    fig2 = px.bar(
        clusters,
        x="archetype",
        y="zone_count",
        color="archetype",
        title="Zones per Archetype",
        labels={"archetype": "Archetype", "zone_count": "Zone Count"},
        color_discrete_map={
            "high_volume_hub": "#636EFA",
            "steady_commercial": "#00CC96",
            "nightlife_entertainment": "#EF553B",
        },
    )
    fig2.update_layout(template="plotly_white", height=350, showlegend=False)
    st.plotly_chart(fig2, use_container_width=True)

with col2:
    fig3 = px.bar(
        clusters,
        x="archetype",
        y="avg_demand",
        color="archetype",
        title="Average Demand by Archetype",
        labels={"archetype": "Archetype", "avg_demand": "Avg Trips/Hour"},
        color_discrete_map={
            "high_volume_hub": "#636EFA",
            "steady_commercial": "#00CC96",
            "nightlife_entertainment": "#EF553B",
        },
    )
    fig3.update_layout(template="plotly_white", height=350, showlegend=False)
    st.plotly_chart(fig3, use_container_width=True)

# Zone table
st.subheader("Zone Details")

zone_details = query("""
    SELECT zc.zone_id, dz.zone_name, dz.borough,
           zc.archetype, ROUND(zc.mean_demand, 1) as avg_demand,
           ROUND(zc.weekend_weekday_ratio, 2) as ww_ratio
    FROM zone_clusters zc
    JOIN dim_zone dz ON dz.location_id = zc.zone_id
    ORDER BY zc.archetype, zc.mean_demand DESC
""")

archetype_filter = st.multiselect(
    "Filter by Archetype",
    clusters["archetype"].tolist(),
    default=clusters["archetype"].tolist(),
)
filtered = zone_details[zone_details["archetype"].isin(archetype_filter)]
st.dataframe(filtered, use_container_width=True, hide_index=True)
