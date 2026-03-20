"""Data preparation for demand forecasting.

Loads from hourly_zone_demand, filters training window, reindexes to full
hourly grid, and creates rolling-origin CV splits.

Training data: all of 2024 + 2025 from Jan 5 onward.
Excluded: Jan 1-4, 2025 (unstable transition window).
"""

import duckdb
import numpy as np
import pandas as pd

from forecasting.config import CV_N_SPLITS, DB_PATH, TOP_N_ZONES


def load_training_data(db_path=None) -> pd.DataFrame:
    """Load hourly zone demand for training.

    Includes all 2024 + 2025 post-Jan-5, excluding Jan 1-4 2025 transition.
    """
    db_path = str(db_path or DB_PATH)
    con = duckdb.connect(db_path, read_only=True)

    df = con.execute("""
        SELECT
            zone_id,
            timestamp_hour,
            trip_count,
            pickup_hour,
            is_weekend,
            is_post_congestion_pricing,
            data_regime,
            avg_fare,
            avg_distance,
            avg_duration_minutes
        FROM hourly_zone_demand
        WHERE timestamp_hour >= '2024-01-01 00:00:00'
          AND NOT (
              timestamp_hour >= '2025-01-01 00:00:00'
              AND timestamp_hour < '2025-01-05 00:00:00'
          )
        ORDER BY zone_id, timestamp_hour
    """).df()

    con.close()

    df["timestamp_hour"] = pd.to_datetime(df["timestamp_hour"])
    df["trip_count"] = df["trip_count"].astype(np.int64)

    return df


def get_top_zones(df: pd.DataFrame, n: int = TOP_N_ZONES) -> list[int]:
    """Return top N zone_ids ranked by total trip count."""
    zone_totals = df.groupby("zone_id")["trip_count"].sum().sort_values(ascending=False)
    return zone_totals.head(n).index.tolist()


def reindex_to_full_grid(df: pd.DataFrame, zone_ids: list[int]) -> pd.DataFrame:
    """Reindex selected zones to valid hourly timestamps only.

    Uses only timestamps that exist in the source data (no Jan 1-4 2025
    ghost rows). Missing (zone, hour) combinations within those valid
    hours are filled with trip_count=0 — a missing row means zero trips.
    """
    df_filtered = df[df["zone_id"].isin(zone_ids)].copy()

    # Use only hours that actually exist in the filtered data
    # This preserves the Jan 1-4 2025 exclusion from load_training_data
    valid_hours = sorted(df_filtered["timestamp_hour"].unique())

    # Build grid: every zone × every valid hour
    grid = pd.MultiIndex.from_product([zone_ids, valid_hours], names=["zone_id", "timestamp_hour"])
    grid_df = pd.DataFrame(index=grid).reset_index()

    # Merge with actual data
    merged = grid_df.merge(df_filtered, on=["zone_id", "timestamp_hour"], how="left")

    # Fill missing trip_count with 0
    merged["trip_count"] = merged["trip_count"].fillna(0).astype(np.int64)

    # Recompute calendar fields for filled rows
    merged["pickup_hour"] = merged["timestamp_hour"].dt.hour
    merged["is_weekend"] = merged["timestamp_hour"].dt.dayofweek.isin([5, 6])
    merged["is_post_congestion_pricing"] = merged["timestamp_hour"] >= pd.Timestamp("2025-01-05")
    merged["data_regime"] = np.where(
        merged["timestamp_hour"] < pd.Timestamp("2025-01-01"),
        "pre_policy",
        "post_policy",
    )

    # Fill remaining NaN columns with 0
    for col in ["avg_fare", "avg_distance", "avg_duration_minutes"]:
        merged[col] = merged[col].fillna(0.0)

    merged = merged.sort_values(["zone_id", "timestamp_hour"]).reset_index(drop=True)

    return merged


def make_rolling_origin_splits(
    df: pd.DataFrame, n_splits: int = CV_N_SPLITS
) -> list[tuple[pd.DataFrame, pd.DataFrame]]:
    """Create expanding-window time-series CV splits.

    Each fold expands the training window. Test window is the next chunk.
    No shuffling, no leakage across time.

    Returns list of (train_df, test_df) tuples.
    """
    unique_dates = sorted(df["timestamp_hour"].dt.date.unique())
    n_dates = len(unique_dates)

    # Reserve first 20% as minimum training, split remaining into n_splits chunks
    min_train_dates = int(n_dates * 0.2)
    remaining = n_dates - min_train_dates
    chunk_size = remaining // (n_splits + 1)

    splits = []
    for i in range(n_splits):
        train_end_idx = min_train_dates + chunk_size * (i + 1)
        test_end_idx = min(train_end_idx + chunk_size, n_dates)

        train_end_date = unique_dates[train_end_idx - 1]
        test_start_date = unique_dates[train_end_idx]
        test_end_date = unique_dates[test_end_idx - 1]

        train_mask = df["timestamp_hour"].dt.date <= train_end_date
        test_mask = (df["timestamp_hour"].dt.date >= test_start_date) & (
            df["timestamp_hour"].dt.date <= test_end_date
        )

        train_df = df[train_mask].copy()
        test_df = df[test_mask].copy()

        if len(test_df) > 0:
            splits.append((train_df, test_df))

    return splits


def load_baseline_2024(db_path=None) -> pd.DataFrame:
    """Load 2024-only baseline data from weekday_hour_baselines for benchmarking."""
    db_path = str(db_path or DB_PATH)
    con = duckdb.connect(db_path, read_only=True)

    df = con.execute("""
        SELECT
            zone_id,
            pickup_day_of_week,
            pickup_hour,
            is_weekend,
            avg_trip_count,
            stddev_trip_count,
            num_days_observed
        FROM weekday_hour_baselines
    """).df()

    con.close()
    return df
