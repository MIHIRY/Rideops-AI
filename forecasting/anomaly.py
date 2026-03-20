"""Anomaly detection for taxi demand.

Flags zone-hours where actual demand falls outside prediction intervals
or exceeds a residual threshold. Uses XGBoost forecasts as the reference
model (best performing).

Anomalies are classified by:
- Detection rule: interval_breach, zscore_breach, or both
- Direction: demand_spike or demand_drop
- Severity: mild, moderate, severe (based on z-score magnitude)

Writes anomalies to DuckDB demand_anomalies table.
"""

from datetime import UTC, datetime

import duckdb
import numpy as np
import pandas as pd

from forecasting.config import DB_PATH

# Anomaly thresholds
RESIDUAL_ZSCORE_THRESHOLD = 3.0  # Flag if |residual| > 3 stddev
RESIDUAL_STD_FLOOR = 1.0  # Prevent z-score blowup on tiny-error zones

# Severity thresholds (based on |z-score|)
SEVERITY_MODERATE = 4.0
SEVERITY_SEVERE = 5.0


def detect_anomalies(db_path=None) -> pd.DataFrame:
    """Detect anomalous zone-hours from XGBoost forecast residuals.

    An anomaly is flagged when:
    1. Actual demand falls outside the prediction interval, OR
    2. The residual (actual - predicted) exceeds 3 stddev of zone-level residuals

    Each anomaly row includes both flags so there's no double-counting.

    Returns DataFrame of anomalies.
    """
    db_path = str(db_path or DB_PATH)
    print("=== Anomaly Detection ===\n")

    # Load XGBoost forecasts (best model)
    print("[1/4] Loading XGBoost forecasts...")
    con = duckdb.connect(db_path, read_only=True)
    df = con.execute("""
        SELECT
            zone_id,
            forecast_datetime,
            actual_demand,
            predicted_demand,
            lower_bound,
            upper_bound
        FROM demand_forecasts
        WHERE model_name = 'xgboost'
        ORDER BY zone_id, forecast_datetime
    """).df()
    con.close()

    df["forecast_datetime"] = pd.to_datetime(df["forecast_datetime"])
    print(f"  Loaded {len(df):,} forecast rows")

    # Compute residuals
    print("\n[2/4] Computing residuals and detecting anomalies...")
    df["residual"] = df["actual_demand"] - df["predicted_demand"]

    # Per-zone residual statistics with stddev floor
    zone_stats = df.groupby("zone_id")["residual"].agg(["mean", "std"]).reset_index()
    zone_stats.columns = ["zone_id", "residual_mean", "residual_std"]
    zone_stats["residual_std"] = zone_stats["residual_std"].clip(lower=RESIDUAL_STD_FLOOR)
    df = df.merge(zone_stats, on="zone_id")

    # Z-score of residual within each zone
    df["residual_zscore"] = (df["residual"] - df["residual_mean"]) / df["residual_std"]

    # Individual detection flags (one row, two flags — no double-counting)
    df["is_interval_breach"] = (df["actual_demand"] < df["lower_bound"]) | (
        df["actual_demand"] > df["upper_bound"]
    )
    df["is_zscore_breach"] = df["residual_zscore"].abs() > RESIDUAL_ZSCORE_THRESHOLD
    df["is_anomaly"] = df["is_interval_breach"] | df["is_zscore_breach"]

    # Detection rule label
    df["detection_rule"] = np.where(
        df["is_interval_breach"] & df["is_zscore_breach"],
        "both",
        np.where(
            df["is_interval_breach"],
            "interval_breach",
            np.where(df["is_zscore_breach"], "zscore_breach", "none"),
        ),
    )

    # Anomaly direction
    df["anomaly_type"] = np.where(
        ~df["is_anomaly"], "normal", np.where(df["residual"] > 0, "demand_spike", "demand_drop")
    )

    # Severity levels based on |z-score|
    abs_z = df["residual_zscore"].abs()
    df["severity"] = np.where(
        ~df["is_anomaly"],
        "normal",
        np.where(
            abs_z >= SEVERITY_SEVERE,
            "severe",
            np.where(abs_z >= SEVERITY_MODERATE, "moderate", "mild"),
        ),
    )

    anomalies = df[df["is_anomaly"]].copy()
    pct = len(anomalies) / len(df) * 100
    print(f"  Total anomalies: {len(anomalies):,} / {len(df):,} ({pct:.1f}%)")
    print(f"  Demand spikes: {(anomalies.anomaly_type == 'demand_spike').sum():,}")
    print(f"  Demand drops: {(anomalies.anomaly_type == 'demand_drop').sum():,}")
    print("  Detection rule breakdown:")
    print(f"    interval_breach only: {(anomalies.detection_rule == 'interval_breach').sum():,}")
    print(f"    zscore_breach only:   {(anomalies.detection_rule == 'zscore_breach').sum():,}")
    print(f"    both:                 {(anomalies.detection_rule == 'both').sum():,}")
    print("  Severity breakdown:")
    print(f"    mild:     {(anomalies.severity == 'mild').sum():,}")
    print(f"    moderate: {(anomalies.severity == 'moderate').sum():,}")
    print(f"    severe:   {(anomalies.severity == 'severe').sum():,}")

    # Summary stats
    print("\n[3/4] Anomaly summary...")
    top_anomaly_zones = anomalies.groupby("zone_id").size().sort_values(ascending=False).head(10)
    print("  Top 10 zones by anomaly count:")
    for zid, count in top_anomaly_zones.items():
        pct = count / len(df[df.zone_id == zid]) * 100
        print(f"    Zone {zid}: {count} anomalies ({pct:.1f}%)")

    # Daily anomaly counts
    anomalies["date"] = anomalies["forecast_datetime"].dt.date
    daily_counts = anomalies.groupby("date").size()
    print(f"\n  Daily anomaly range: {daily_counts.min()} to {daily_counts.max()}")
    print(f"  Mean daily anomalies: {daily_counts.mean():.0f}")

    # Write to DuckDB
    print("\n[4/4] Writing to demand_anomalies table...")
    anomaly_output = anomalies[
        [
            "zone_id",
            "forecast_datetime",
            "actual_demand",
            "predicted_demand",
            "lower_bound",
            "upper_bound",
            "residual",
            "residual_zscore",
            "anomaly_type",
            "detection_rule",
            "severity",
            "is_interval_breach",
            "is_zscore_breach",
        ]
    ].copy()
    anomaly_output["detected_at"] = datetime.now(UTC).isoformat()

    _write_to_duckdb(anomaly_output, db_path)

    return anomaly_output


def _write_to_duckdb(df: pd.DataFrame, db_path: str) -> None:
    """Write anomaly DataFrame to DuckDB."""
    con = duckdb.connect(db_path)
    con.execute("DROP TABLE IF EXISTS demand_anomalies")
    con.execute("CREATE TABLE demand_anomalies AS SELECT * FROM df")
    row_count = con.execute("SELECT COUNT(*) FROM demand_anomalies").fetchone()[0]
    print(f"  demand_anomalies table: {row_count:,} rows")
    con.close()


if __name__ == "__main__":
    detect_anomalies()
