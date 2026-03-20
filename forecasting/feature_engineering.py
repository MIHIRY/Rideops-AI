"""Feature engineering for demand forecasting.

Builds an enriched DataFrame with lag, rolling, calendar, and Fourier features.
Returns the full DataFrame — splitting into X/y happens later in training.
"""

import numpy as np
import pandas as pd

from forecasting.config import FOURIER_PERIODS, LAG_HOURS, ROLLING_WINDOWS

# Feature columns used by learned models (excludes zone_id — handled separately)
NUMERIC_FEATURE_COLUMNS = [
    # Lags
    "lag_1h",
    "lag_2h",
    "lag_24h",
    "lag_48h",
    "lag_168h",
    # Rolling means
    "rolling_mean_6h",
    "rolling_mean_24h",
    "rolling_mean_168h",
    # Calendar
    "hour",
    "day_of_week",
    "month",
    "is_weekend_int",
    "is_post_congestion_int",
    # Fourier seasonality
    "sin_daily",
    "cos_daily",
    "sin_weekly",
    "cos_weekly",
]

TARGET_COLUMN = "trip_count"


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Build all features on the full DataFrame.

    Expects columns: zone_id, timestamp_hour, trip_count, is_weekend,
    is_post_congestion_pricing.

    Returns enriched DataFrame with all features. Rows with NaN from
    lag/rolling computation (first 168h per zone) are dropped.
    """
    df = df.copy()
    df = df.sort_values(["zone_id", "timestamp_hour"]).reset_index(drop=True)

    # --- Lag features (per zone) ---
    for lag in LAG_HOURS:
        df[f"lag_{lag}h"] = df.groupby("zone_id")["trip_count"].shift(lag)

    # --- Rolling mean features (per zone) ---
    for window in ROLLING_WINDOWS:
        df[f"rolling_mean_{window}h"] = df.groupby("zone_id")["trip_count"].transform(
            lambda s: s.shift(1).rolling(window, min_periods=1).mean()
        )

    # --- Calendar features ---
    df["hour"] = df["timestamp_hour"].dt.hour
    df["day_of_week"] = df["timestamp_hour"].dt.dayofweek  # 0=Mon, 6=Sun
    df["month"] = df["timestamp_hour"].dt.month
    df["is_weekend_int"] = df["is_weekend"].astype(int)
    df["is_post_congestion_int"] = df["is_post_congestion_pricing"].astype(int)

    # --- Fourier seasonality (per-zone phase reference) ---
    t = df.groupby("zone_id")["timestamp_hour"].transform(
        lambda s: (s - s.min()).dt.total_seconds() / 3600
    )

    for period in FOURIER_PERIODS:
        label = "daily" if period == 24 else "weekly"
        df[f"sin_{label}"] = np.sin(2 * np.pi * t / period)
        df[f"cos_{label}"] = np.cos(2 * np.pi * t / period)

    # --- Drop rows with NaN from lags (first 168h per zone) ---
    max_lag = max(LAG_HOURS)
    df = df.dropna(subset=[f"lag_{max_lag}h"]).reset_index(drop=True)

    return df


def get_feature_matrix(
    df: pd.DataFrame, model_type: str = "xgboost"
) -> tuple[pd.DataFrame, pd.Series]:
    """Extract X (features) and y (target) from enriched DataFrame.

    Args:
        df: DataFrame from build_features()
        model_type: 'xgboost' (zone_id as int) or 'elasticnet' (zone_id one-hot)

    Returns:
        (X, y) tuple
    """
    feature_cols = NUMERIC_FEATURE_COLUMNS.copy()

    if model_type == "xgboost":
        # XGBoost handles integer zone_id natively
        feature_cols.append("zone_id")
        X = df[feature_cols].copy()
    elif model_type == "elasticnet":
        # One-hot encode zone_id for ElasticNet (no fake ordinal relationships)
        X = df[feature_cols].copy()
        zone_dummies = pd.get_dummies(df["zone_id"], prefix="zone", dtype=int)
        X = pd.concat([X, zone_dummies], axis=1)
    else:
        X = df[feature_cols].copy()

    y = df[TARGET_COLUMN].copy()

    return X, y
