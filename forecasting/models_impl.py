"""Forecasting model implementations.

Three models:
- BaselineModel: same hour last week (lag_168h) + residual quantile intervals
- XGBoostDemandModel: quantile regression for native prediction intervals
- ElasticNetDemandModel: point prediction + residual bootstrap intervals

Each model: fit(), predict() -> (point, lower, upper), save(), load()
One global model per algorithm (not per-zone).
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import ElasticNetCV
from xgboost import XGBRegressor

from forecasting.config import (
    ELASTICNET_PARAMS,
    QUANTILE_LOWER,
    QUANTILE_UPPER,
    XGB_PARAMS,
)


class BaselineModel:
    """Predict demand = same hour last week (lag_168h).

    Prediction intervals from historical residual quantiles.
    """

    def __init__(self):
        self.residual_lower = 0.0
        self.residual_upper = 0.0
        self.name = "baseline"

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "BaselineModel":
        """Compute residual quantiles from training data."""
        predictions = X["lag_168h"].values
        residuals = y.values - predictions
        self.residual_lower = np.nanpercentile(residuals, QUANTILE_LOWER * 100)
        self.residual_upper = np.nanpercentile(residuals, QUANTILE_UPPER * 100)
        return self

    def predict(self, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return (point, lower, upper) predictions."""
        point = X["lag_168h"].values.astype(float)
        lower = np.maximum(point + self.residual_lower, 0)
        upper = point + self.residual_upper
        return point, lower, upper

    def save(self, path: Path) -> None:
        joblib.dump(self, path)

    @classmethod
    def load(cls, path: Path) -> "BaselineModel":
        return joblib.load(path)


class XGBoostDemandModel:
    """XGBoost with quantile regression for native prediction intervals.

    Fits 3 models: lower (5th), median (50th), upper (95th) quantiles.
    """

    def __init__(self):
        self.model_lower = None
        self.model_median = None
        self.model_upper = None
        self.name = "xgboost"

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "XGBoostDemandModel":
        """Fit three quantile regression models."""
        params = XGB_PARAMS.copy()

        self.model_lower = XGBRegressor(
            objective="reg:quantileerror", quantile_alpha=QUANTILE_LOWER, **params
        )
        self.model_median = XGBRegressor(
            objective="reg:quantileerror", quantile_alpha=0.5, **params
        )
        self.model_upper = XGBRegressor(
            objective="reg:quantileerror", quantile_alpha=QUANTILE_UPPER, **params
        )

        self.model_lower.fit(X, y, verbose=False)
        self.model_median.fit(X, y, verbose=False)
        self.model_upper.fit(X, y, verbose=False)

        return self

    def predict(self, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return (point, lower, upper) predictions."""
        point = self.model_median.predict(X)
        lower = np.maximum(self.model_lower.predict(X), 0)
        upper = self.model_upper.predict(X)

        # Ensure lower <= point <= upper
        lower = np.minimum(lower, point)
        upper = np.maximum(upper, point)

        return point, lower, upper

    def save(self, path: Path) -> None:
        joblib.dump(self, path)

    @classmethod
    def load(cls, path: Path) -> "XGBoostDemandModel":
        return joblib.load(path)


class ElasticNetDemandModel:
    """ElasticNet with residual bootstrapping for prediction intervals.

    Uses ElasticNetCV for automatic alpha/l1_ratio tuning.
    Intervals from training residual quantiles.
    """

    def __init__(self):
        self.model = None
        self.residual_lower = 0.0
        self.residual_upper = 0.0
        self.name = "elasticnet"

    def fit(self, X: pd.DataFrame, y: pd.Series) -> "ElasticNetDemandModel":
        """Fit ElasticNetCV and compute residual quantiles."""
        self.model = ElasticNetCV(
            l1_ratio=[0.1, 0.5, 0.7, 0.9, 0.95, 1.0],
            cv=5,
            **ELASTICNET_PARAMS,
        )
        self.model.fit(X, y)

        # Compute residual quantiles for intervals
        train_pred = self.model.predict(X)
        residuals = y.values - train_pred
        self.residual_lower = np.percentile(residuals, QUANTILE_LOWER * 100)
        self.residual_upper = np.percentile(residuals, QUANTILE_UPPER * 100)

        return self

    def predict(self, X: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return (point, lower, upper) predictions."""
        point = self.model.predict(X)
        lower = np.maximum(point + self.residual_lower, 0)
        upper = point + self.residual_upper
        return point, lower, upper

    def save(self, path: Path) -> None:
        joblib.dump(self, path)

    @classmethod
    def load(cls, path: Path) -> "ElasticNetDemandModel":
        return joblib.load(path)


# Registry for convenience
MODEL_REGISTRY = {
    "baseline": BaselineModel,
    "xgboost": XGBoostDemandModel,
    "elasticnet": ElasticNetDemandModel,
}
