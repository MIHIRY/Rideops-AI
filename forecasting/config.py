"""Forecasting pipeline configuration."""

from pathlib import Path

# Paths
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "rideops.duckdb"
MODELS_DIR = Path(__file__).resolve().parent / "models"

# Model selection
MODELS = ["baseline", "xgboost", "elasticnet"]

# Training
CV_N_SPLITS = 5  # Rolling-origin CV folds
TOP_N_ZONES = 50  # Train on top 50 zones by trip volume
FORECAST_HORIZON_HOURS = 24

# Prediction intervals
PREDICTION_INTERVAL_ALPHA = 0.1  # 90% intervals (5th and 95th percentile)
QUANTILE_LOWER = 0.05
QUANTILE_UPPER = 0.95

# XGBoost hyperparams
XGB_PARAMS = {
    "n_estimators": 300,
    "max_depth": 6,
    "learning_rate": 0.05,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "random_state": 42,
}

# ElasticNet hyperparams
ELASTICNET_PARAMS = {
    "max_iter": 1000,
    "random_state": 42,
}

# Feature engineering
LAG_HOURS = [1, 2, 24, 48, 168]  # 1h, 2h, 24h, 48h, 1 week
ROLLING_WINDOWS = [6, 24, 168]  # 6h, 24h, 7-day rolling means
FOURIER_PERIODS = [24, 168]  # Daily and weekly seasonality
