"""Tests for forecasting feature engineering and data prep utilities."""

import numpy as np
import pandas as pd

from forecasting.config import LAG_HOURS
from forecasting.data_prep import make_rolling_origin_splits
from forecasting.feature_engineering import (
    NUMERIC_FEATURE_COLUMNS,
    TARGET_COLUMN,
    build_features,
    get_feature_matrix,
)


def _make_sample_data(n_hours: int = 500, n_zones: int = 2) -> pd.DataFrame:
    """Create a synthetic hourly demand DataFrame for testing."""
    rows = []
    base = pd.Timestamp("2025-01-10")
    for z in range(1, n_zones + 1):
        for h in range(n_hours):
            ts = base + pd.Timedelta(hours=h)
            rows.append(
                {
                    "zone_id": z,
                    "timestamp_hour": ts,
                    "trip_count": np.random.poisson(50 + 10 * np.sin(h * np.pi / 12)),
                    "pickup_hour": ts.hour,
                    "is_weekend": ts.dayofweek in (5, 6),
                    "is_post_congestion_pricing": True,
                    "data_regime": "post_policy",
                    "avg_fare": 15.0 + np.random.normal(0, 2),
                    "avg_distance": 3.0 + np.random.normal(0, 0.5),
                    "avg_duration_minutes": 12.0 + np.random.normal(0, 2),
                }
            )
    return pd.DataFrame(rows)


class TestFeatureEngineering:
    """Feature computation correctness."""

    def test_build_features_adds_columns(self):
        df = _make_sample_data(300)
        enriched = build_features(df)

        # All expected feature columns should exist
        for col in NUMERIC_FEATURE_COLUMNS:
            assert col in enriched.columns, f"Missing feature column: {col}"

    def test_lag_features_correct(self):
        df = _make_sample_data(300, n_zones=1)
        enriched = build_features(df)

        # After dropping NaN rows, lag_1h should equal previous trip_count
        zone_df = enriched[enriched["zone_id"] == 1].reset_index(drop=True)
        if len(zone_df) > 1:
            # lag_1h at row i should equal trip_count at row i-1 (for sorted data)
            for i in range(1, min(5, len(zone_df))):
                assert zone_df.loc[i, "lag_1h"] == zone_df.loc[i - 1, "trip_count"]

    def test_no_nan_after_build(self):
        df = _make_sample_data(300)
        enriched = build_features(df)
        lag_cols = [f"lag_{h}h" for h in LAG_HOURS]
        assert not enriched[lag_cols].isna().any().any()

    def test_fourier_features_bounded(self):
        df = _make_sample_data(300)
        enriched = build_features(df)

        for col in ["sin_daily", "cos_daily", "sin_weekly", "cos_weekly"]:
            assert enriched[col].min() >= -1.0001
            assert enriched[col].max() <= 1.0001

    def test_calendar_features_ranges(self):
        df = _make_sample_data(300)
        enriched = build_features(df)

        assert enriched["hour"].min() >= 0
        assert enriched["hour"].max() <= 23
        assert enriched["day_of_week"].min() >= 0
        assert enriched["day_of_week"].max() <= 6
        assert enriched["month"].min() >= 1
        assert enriched["month"].max() <= 12


class TestFeatureMatrix:
    """Feature matrix extraction."""

    def test_xgboost_includes_zone_id(self):
        df = _make_sample_data(300)
        enriched = build_features(df)
        X, y = get_feature_matrix(enriched, model_type="xgboost")
        assert "zone_id" in X.columns

    def test_elasticnet_one_hot_zones(self):
        df = _make_sample_data(300, n_zones=3)
        enriched = build_features(df)
        X, y = get_feature_matrix(enriched, model_type="elasticnet")
        zone_cols = [c for c in X.columns if c.startswith("zone_")]
        assert len(zone_cols) == 3  # one per zone

    def test_target_column(self):
        df = _make_sample_data(300)
        enriched = build_features(df)
        X, y = get_feature_matrix(enriched)
        assert y.name == TARGET_COLUMN
        assert len(X) == len(y)


class TestRollingOriginSplits:
    """Time-series cross-validation splits."""

    def test_correct_number_of_splits(self):
        df = _make_sample_data(800)
        splits = make_rolling_origin_splits(df, n_splits=3)
        assert len(splits) == 3

    def test_no_temporal_leakage(self):
        df = _make_sample_data(800)
        splits = make_rolling_origin_splits(df, n_splits=3)

        for train_df, test_df in splits:
            train_max = train_df["timestamp_hour"].max()
            test_min = test_df["timestamp_hour"].min()
            assert train_max < test_min, "Training data leaks into test set"

    def test_expanding_training_window(self):
        df = _make_sample_data(800)
        splits = make_rolling_origin_splits(df, n_splits=3)

        train_sizes = [len(train) for train, _ in splits]
        for i in range(1, len(train_sizes)):
            assert train_sizes[i] > train_sizes[i - 1], "Training window not expanding"

    def test_non_empty_splits(self):
        df = _make_sample_data(800)
        splits = make_rolling_origin_splits(df, n_splits=3)

        for train_df, test_df in splits:
            assert len(train_df) > 0
            assert len(test_df) > 0
