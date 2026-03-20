"""Forecasting — Zone-level demand predictions with intervals."""

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.utils.db import query

st.title("Demand Forecasting")

# Zone selector
zones = query("""
    SELECT DISTINCT df.zone_id, dz.zone_name
    FROM demand_forecasts df
    JOIN dim_zone dz ON dz.location_id = df.zone_id
    ORDER BY dz.zone_name
""")
zone_options = {f"{row.zone_name} ({row.zone_id})": row.zone_id for _, row in zones.iterrows()}
selected_label = st.selectbox("Select Zone", list(zone_options.keys()))
selected_zone = zone_options[selected_label]

# Date range
col1, col2 = st.columns(2)
with col1:
    start_date = st.date_input("Start Date", value=None)
with col2:
    end_date = st.date_input("End Date", value=None)

date_filter = ""
if start_date:
    date_filter += f" AND CAST(forecast_datetime AS DATE) >= '{start_date}'"
if end_date:
    date_filter += f" AND CAST(forecast_datetime AS DATE) <= '{end_date}'"

# Forecast with prediction intervals
st.subheader("Actual vs Predicted (XGBoost)")

forecast_data = query(f"""
    SELECT forecast_datetime, actual_demand, predicted_demand,
           lower_bound, upper_bound
    FROM demand_forecasts
    WHERE zone_id = {selected_zone}
      AND model_name = 'xgboost'
      {date_filter}
    ORDER BY forecast_datetime
    LIMIT 500
""")

if forecast_data.empty:
    st.warning("No forecast data for selected filters.")
else:
    fig1 = go.Figure()
    # Prediction interval band
    fig1.add_trace(
        go.Scatter(
            x=forecast_data["forecast_datetime"],
            y=forecast_data["upper_bound"],
            mode="lines",
            line=dict(width=0),
            showlegend=False,
        )
    )
    fig1.add_trace(
        go.Scatter(
            x=forecast_data["forecast_datetime"],
            y=forecast_data["lower_bound"],
            mode="lines",
            line=dict(width=0),
            fill="tonexty",
            fillcolor="rgba(99, 110, 250, 0.15)",
            name="90% Prediction Interval",
        )
    )
    # Actual
    fig1.add_trace(
        go.Scatter(
            x=forecast_data["forecast_datetime"],
            y=forecast_data["actual_demand"],
            mode="lines",
            name="Actual",
            line=dict(color="#EF553B"),
        )
    )
    # Predicted
    fig1.add_trace(
        go.Scatter(
            x=forecast_data["forecast_datetime"],
            y=forecast_data["predicted_demand"],
            mode="lines",
            name="Predicted",
            line=dict(color="#636EFA"),
        )
    )
    fig1.update_layout(
        template="plotly_white",
        height=450,
        title=f"Forecast: {selected_label}",
        xaxis_title="Date",
        yaxis_title="Demand (trips/hour)",
    )
    st.plotly_chart(fig1, use_container_width=True)

st.divider()

# Model comparison
st.subheader("Model Comparison (All Zones)")

model_metrics = query("""
    SELECT model_name,
           ROUND(AVG(ABS(actual_demand - predicted_demand)), 1) as mae,
           ROUND(SQRT(AVG(POWER(actual_demand - predicted_demand, 2))), 1) as rmse,
           ROUND(SUM(CASE WHEN actual_demand >= lower_bound AND actual_demand <= upper_bound
                      THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as coverage_pct
    FROM demand_forecasts
    GROUP BY model_name
    ORDER BY mae
""")

col1, col2 = st.columns(2)

with col1:
    fig2 = px.bar(
        model_metrics,
        x="model_name",
        y="mae",
        color="model_name",
        title="Mean Absolute Error by Model",
        labels={"model_name": "Model", "mae": "MAE"},
    )
    fig2.update_layout(template="plotly_white", height=350, showlegend=False)
    st.plotly_chart(fig2, use_container_width=True)

with col2:
    fig3 = px.bar(
        model_metrics,
        x="model_name",
        y="coverage_pct",
        color="model_name",
        title="Prediction Interval Coverage (target: 90%)",
        labels={"model_name": "Model", "coverage_pct": "Coverage %"},
    )
    fig3.add_hline(y=90, line_dash="dash", line_color="red", annotation_text="90% target")
    fig3.update_layout(template="plotly_white", height=350, showlegend=False)
    st.plotly_chart(fig3, use_container_width=True)

st.dataframe(model_metrics, use_container_width=True, hide_index=True)
