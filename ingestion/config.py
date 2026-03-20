"""Centralized configuration for data ingestion."""

from pathlib import Path

TLC_BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data"
ZONE_LOOKUP_URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAW_DIR = DATA_DIR / "raw"
DB_PATH = DATA_DIR / "rideops.duckdb"

# Year-to-months mapping for download/ingestion
YEARS_CONFIG: dict[int, list[int]] = {
    2024: list(range(1, 13)),  # Full year: Jan-Dec
    2025: list(range(1, 12)),  # Available: Jan-Nov
}

# Columns that only exist in 2025 data (congestion pricing started Jan 5, 2025)
KNOWN_2025_ONLY_COLUMNS = ["cbd_congestion_fee"]
