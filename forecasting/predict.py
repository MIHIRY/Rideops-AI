"""Generate forecasts and write to DuckDB demand_forecasts table.

Loads saved models, generates predictions for the most recent data window,
and writes results to the database for consumption by the agent and dashboard.
"""

from datetime import datetime

import duckdb
import joblib
import numpy as np
import pandas as pd

from forecasting.config import DB_PATH, MODELS_DIR, TOP_N_ZONES
from forecasting.data_prep import (
    get_top_zones,
    load_training_data,
    reindex_to_full_grid,
)
from forecasting.feature_engineering import build_features, get_feature_matrix
from forecasting.models_impl import MODEL_REGISTRY


def generate_forecasts(db_path=None) -> pd.DataFrame:
    """Generate forecasts using saved models and write to DuckDB.

    Uses the most recent data to produce predictions for the last
    available period. For zones not in top N, baseline predictions
    are generated from lag_168h only.

    Returns the forecast DataFrame.
    """
    db_path = db_path or DB_PATH
    print("=== Generating Forecasts ===\n")

    # Load saved model artifacts
    print("[1/5] Loading saved models...")
    models = {}
    for name, cls in MODEL_REGISTRY.items():
        model_path = MODELS_DIR / f"{name}_model.joblib"
        if model_path.exists():
            models[name] = cls.load(model_path)
            print(f"  Loaded {name} from {model_path}")
        else:
            print(f"  [WARN] {name} model not found at {model_path}")

    # Load top zones list
    top_zones_path = MODELS_DIR / "top_zones.joblib"
    if top_zones_path.exists():
        top_zones = joblib.load(top_zones_path)
        print(f"  Loaded top zones list ({len(top_zones)} zones)")
    else:
        print("  [WARN] Top zones list not found, recomputing...")
        df_raw = load_training_data(db_path)
        top_zones = get_top_zones(df_raw, TOP_N_ZONES)

    # Load and prepare data
    print("\n[2/5] Loading data and building features...")
    df_raw = load_training_data(db_path)
    grid = reindex_to_full_grid(df_raw, top_zones)
    feat = build_features(grid)
    print(f"  Feature rows: {len(feat):,}")

    # Generate predictions for all rows
    print("\n[3/5] Generating predictions...")
    generated_at = datetime.utcnow().isoformat()
    all_forecasts = []

    for name, model in models.items():
        model_type = name if name in ("xgboost", "elasticnet") else "xgboost"
        X, y = get_feature_matrix(feat, model_type)

        point, lower, upper = model.predict(X)

        model_df = pd.DataFrame(
            {
                "zone_id": feat["zone_id"].values,
                "forecast_datetime": feat["timestamp_hour"].values,
                "actual_demand": y.values,
                "predicted_demand": np.round(point, 1),
                "lower_bound": np.round(np.maximum(lower, 0), 1),
                "upper_bound": np.round(upper, 1),
                "model_name": name,
                "generated_at": generated_at,
            }
        )

        all_forecasts.append(model_df)
        print(f"  {name}: {len(model_df):,} predictions")

    forecasts_df = pd.concat(all_forecasts, ignore_index=True)

    # Write to DuckDB
    print(f"\n[4/5] Writing {len(forecasts_df):,} rows to demand_forecasts table...")
    _write_to_duckdb(forecasts_df, db_path)

    # Summary
    print("\n[5/5] Summary:")
    for name in models:
        subset = forecasts_df[forecasts_df["model_name"] == name]
        mae = np.mean(np.abs(subset["actual_demand"] - subset["predicted_demand"]))
        print(f"  {name}: {len(subset):,} rows, MAE={mae:.1f}")

    print(f"\nTotal rows written: {len(forecasts_df):,}")
    return forecasts_df


def _write_to_duckdb(df: pd.DataFrame, db_path) -> None:
    """Write forecast DataFrame to DuckDB demand_forecasts table."""
    con = duckdb.connect(str(db_path))

    con.execute("DROP TABLE IF EXISTS demand_forecasts")
    con.execute("""
        CREATE TABLE demand_forecasts AS
        SELECT * FROM df
    """)

    row_count = con.execute("SELECT COUNT(*) FROM demand_forecasts").fetchone()[0]
    print(f"  demand_forecasts table: {row_count:,} rows")

    con.close()


if __name__ == "__main__":
    generate_forecasts()
