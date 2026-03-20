"""RideOps AI — NYC Taxi Demand Intelligence Platform.

Entry point for the Streamlit app. Configures page layout and sidebar navigation.
"""

import streamlit as st

st.set_page_config(
    page_title="RideOps AI",
    page_icon="https://em-content.zobj.net/source/twitter/408/taxi_1f695.png",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Landing page
st.title("RideOps AI")
st.subheader("NYC Yellow Taxi Demand Intelligence Platform")

st.markdown("""
An end-to-end analytics and forecasting platform for NYC Yellow Taxi operations,
built with DuckDB, dbt, XGBoost, and Claude AI.

**Data:** 85M+ trips across 2024-2025, including the Jan 5, 2025 congestion pricing launch.

---

### Features

Use the sidebar to navigate:

- **Dashboard** — KPIs and borough demand trends
- **Congestion Analysis** — Exploratory before/after comparisons
- **Forecasting** — Zone-level demand predictions with intervals
- **Anomaly Detection** — Unusual demand spikes and drops
- **Spatial** — NYC taxi zone choropleth heatmaps
- **Borough & Airport** — Borough trends, JFK vs LaGuardia
- **Zone Clusters** — Demand archetype profiles
- **AI Assistant** — Ask questions in natural language
""")
