"""Training pipeline for demand forecasting.

Loads data, builds features, runs rolling-origin CV for all 3 models,
reports metrics, and saves best models.
"""

import joblib
import numpy as np
import pandas as pd

from forecasting.config import CV_N_SPLITS, MODELS_DIR, TOP_N_ZONES
from forecasting.data_prep import (
    get_top_zones,
    load_training_data,
    make_rolling_origin_splits,
    reindex_to_full_grid,
)
from forecasting.feature_engineering import (
    build_features,
    get_feature_matrix,
)
from forecasting.models_impl import MODEL_REGISTRY


def evaluate_fold(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_lower: np.ndarray,
    y_upper: np.ndarray,
) -> dict:
    """Compute evaluation metrics for a single CV fold."""
    mae = np.mean(np.abs(y_true - y_pred))
    rmse = np.sqrt(np.mean((y_true - y_pred) ** 2))

    # MAPE (avoid division by zero)
    nonzero_mask = y_true > 0
    if nonzero_mask.sum() > 0:
        residuals = np.abs((y_true[nonzero_mask] - y_pred[nonzero_mask]) / y_true[nonzero_mask])
        mape = np.mean(residuals) * 100
    else:
        mape = np.nan

    # Interval coverage: % of actuals within [lower, upper]
    in_interval = ((y_true >= y_lower) & (y_true <= y_upper)).mean() * 100

    return {"mae": mae, "rmse": rmse, "mape": mape, "coverage_pct": in_interval}


def train_and_evaluate(db_path=None) -> dict:
    """Full training pipeline: load → features → CV → save models.

    Returns dict of model_name -> {metrics, model_object}.
    """
    print("=== Demand Forecasting Training Pipeline ===\n")

    # 1. Load data
    print("[1/5] Loading training data...")
    df_raw = load_training_data(db_path)
    print(f"  Loaded {len(df_raw):,} rows")

    # 2. Select top zones and reindex
    print(f"\n[2/5] Selecting top {TOP_N_ZONES} zones and reindexing...")
    top_zones = get_top_zones(df_raw, TOP_N_ZONES)
    df_grid = reindex_to_full_grid(df_raw, top_zones)
    print(f"  Full grid: {len(df_grid):,} rows ({len(top_zones)} zones)")

    # 3. Build features
    print("\n[3/5] Building features...")
    df_feat = build_features(df_grid)
    print(f"  After feature engineering: {len(df_feat):,} rows")
    print(f"  Date range: {df_feat['timestamp_hour'].min()} to {df_feat['timestamp_hour'].max()}")

    # 4. Rolling-origin CV
    print(f"\n[4/5] Running {CV_N_SPLITS}-fold rolling-origin CV...")
    splits = make_rolling_origin_splits(df_feat, CV_N_SPLITS)
    print(f"  Created {len(splits)} CV splits")

    results = {}
    for model_name, model_cls in MODEL_REGISTRY.items():
        print(f"\n  --- {model_name.upper()} ---")
        fold_metrics = []

        model_type = model_name if model_name in ("xgboost", "elasticnet") else "xgboost"

        for fold_idx, (train_df, test_df) in enumerate(splits):
            X_train, y_train = get_feature_matrix(train_df, model_type)
            X_test, y_test = get_feature_matrix(test_df, model_type)

            # Align columns for elasticnet (one-hot zones may differ between folds)
            if model_name == "elasticnet":
                X_train, X_test = _align_columns(X_train, X_test)

            model = model_cls()
            model.fit(X_train, y_train)
            point, lower, upper = model.predict(X_test)

            metrics = evaluate_fold(y_test.values, point, lower, upper)
            fold_metrics.append(metrics)
            print(
                f"  Fold {fold_idx + 1}: MAE={metrics['mae']:.1f}  "
                f"RMSE={metrics['rmse']:.1f}  "
                f"MAPE={metrics['mape']:.1f}%  "
                f"Coverage={metrics['coverage_pct']:.1f}%"
            )

        # Average metrics across folds
        avg_metrics = {k: np.nanmean([m[k] for m in fold_metrics]) for k in fold_metrics[0]}
        results[model_name] = {"avg_metrics": avg_metrics, "fold_metrics": fold_metrics}
        print(
            f"  AVG:    MAE={avg_metrics['mae']:.1f}  "
            f"RMSE={avg_metrics['rmse']:.1f}  "
            f"MAPE={avg_metrics['mape']:.1f}%  "
            f"Coverage={avg_metrics['coverage_pct']:.1f}%"
        )

    # 5. Train final models on full data and save
    print("\n[5/5] Training final models on full data and saving...")
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    for model_name, model_cls in MODEL_REGISTRY.items():
        model_type = model_name if model_name in ("xgboost", "elasticnet") else "xgboost"
        X_full, y_full = get_feature_matrix(df_feat, model_type)

        model = model_cls()
        model.fit(X_full, y_full)

        model_path = MODELS_DIR / f"{model_name}_model.joblib"
        model.save(model_path)
        print(f"  Saved {model_name} -> {model_path}")
        results[model_name]["model"] = model

    # Save top zones list and feature column info for prediction
    joblib.dump(top_zones, MODELS_DIR / "top_zones.joblib")
    print(f"  Saved top zones list -> {MODELS_DIR / 'top_zones.joblib'}")

    # Print summary
    _print_summary(results)

    return results


def _align_columns(X_train: pd.DataFrame, X_test: pd.DataFrame):
    """Align one-hot encoded columns between train and test sets."""
    all_cols = sorted(set(X_train.columns) | set(X_test.columns))
    X_train = X_train.reindex(columns=all_cols, fill_value=0)
    X_test = X_test.reindex(columns=all_cols, fill_value=0)
    return X_train, X_test


def _print_summary(results: dict) -> None:
    """Print final comparison summary."""
    print("\n" + "=" * 60)
    print("FINAL MODEL COMPARISON")
    print("=" * 60)
    print(f"{'Model':<15} {'MAE':>8} {'RMSE':>8} {'MAPE%':>8} {'Coverage%':>10}")
    print("-" * 60)

    baseline_mae = results["baseline"]["avg_metrics"]["mae"]

    for name, res in results.items():
        m = res["avg_metrics"]
        improvement = ((baseline_mae - m["mae"]) / baseline_mae * 100) if name != "baseline" else 0
        suffix = f"  ({improvement:+.1f}% vs baseline)" if name != "baseline" else ""
        print(
            f"{name:<15} {m['mae']:>8.1f} {m['rmse']:>8.1f} "
            f"{m['mape']:>8.1f} {m['coverage_pct']:>10.1f}{suffix}"
        )

    print("=" * 60)


if __name__ == "__main__":
    train_and_evaluate()
