"""AI Agent configuration."""

from pathlib import Path

# Model
MODEL = "claude-sonnet-4-6"
MAX_TURNS = 10
MAX_QUERY_ROWS = 500

# Paths
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "rideops.duckdb"
PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"

# Table whitelist — only these tables can be queried
ALLOWED_TABLES = [
    # Marts
    "fact_trips",
    "dim_zone",
    "dim_date",
    # Metrics
    "hourly_zone_demand",
    "daily_borough_demand",
    "airport_trip_summary",
    "weekday_hour_baselines",
    "congestion_immediate_window",
    "congestion_yoy_comparison",
    "congestion_zone_split",
    # ML outputs
    "demand_forecasts",
    "demand_anomalies",
    "zone_clusters",
]
