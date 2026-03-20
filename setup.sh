#!/usr/bin/env bash
# RideOps AI — Unix/Mac Setup Script
# Usage: bash setup.sh

set -euo pipefail

echo "=== RideOps AI Setup ==="
echo ""

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# 1. Check uv
echo "[1/6] Checking uv..."
if ! command -v uv &>/dev/null; then
    echo "  uv not found. Installing..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
fi
echo "  uv OK"

# 2. Sync dependencies
echo "[2/6] Syncing dependencies..."
uv sync --extra dev
echo "  Dependencies synced"

# 3. Check for raw data
echo "[3/6] Checking raw data..."
PARQUET_COUNT=$(find data/raw -name "*.parquet" 2>/dev/null | wc -l)
if [ "$PARQUET_COUNT" -eq 0 ]; then
    echo "  No parquet files found in data/raw/"
    echo "  Download TLC data first:"
    echo "    .venv/bin/python -m ingestion.download_tlc_data"
    echo "  Then re-run: bash setup.sh"
    exit 1
fi
echo "  Found $PARQUET_COUNT parquet files"

# 4. Ingest into DuckDB
echo "[4/6] Ingesting raw data into DuckDB..."
.venv/bin/python -m ingestion.load_raw
echo "  Ingestion complete"

# 5. dbt build
echo "[5/6] Running dbt deps + build..."
DBT_EXE=".venv/bin/dbt"
if [ ! -f "$DBT_EXE" ]; then
    DBT_EXE="dbt"
fi
$DBT_EXE deps --profiles-dir . --project-dir dbt_project
$DBT_EXE build --profiles-dir . --project-dir dbt_project
echo "  dbt build complete"

# 6. Train models + download GeoJSON
echo "[6/6] Training models & downloading GeoJSON..."
.venv/bin/python -m forecasting.train
.venv/bin/python -m forecasting.predict
.venv/bin/python -m forecasting.anomaly
.venv/bin/python -m forecasting.clustering
.venv/bin/python scripts/download_geojson.py
echo "  Training & GeoJSON complete"

echo ""
echo "=== Setup complete! ==="
echo "Launch the app: .venv/bin/python -m streamlit run app/streamlit_app.py"
