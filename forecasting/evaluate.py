"""Evaluation pipeline for demand forecasting.

Compares all models against baseline across multiple dimensions:
- Aggregate metrics (MAE, RMSE, MAPE, coverage)
- Per-zone performance breakdown
- Where baseline still wins vs where learned models improve most
- Prediction interval calibration check
- 2024 baseline benchmark comparison
- Outputs report to evaluation/forecast_eval.md
"""

from pathlib import Path

import numpy as np
import pandas as pd

from forecasting.config import TOP_N_ZONES
from forecasting.data_prep import (
    get_top_zones,
    load_baseline_2024,
    load_training_data,
    make_rolling_origin_splits,
    reindex_to_full_grid,
)
from forecasting.feature_engineering import build_features, get_feature_matrix
from forecasting.models_impl import MODEL_REGISTRY

EVAL_DIR = Path(__file__).resolve().parent.parent / "evaluation"


def run_evaluation(db_path=None) -> str:
    """Run full evaluation and return markdown report."""
    print("=== Forecast Evaluation Pipeline ===\n")

    # Load and prepare data (same as training)
    print("[1/6] Loading data and building features...")
    df_raw = load_training_data(db_path)
    top_zones = get_top_zones(df_raw, TOP_N_ZONES)
    grid = reindex_to_full_grid(df_raw, top_zones)
    feat = build_features(grid)

    # Use last CV fold as the evaluation set (most realistic — latest data)
    splits = make_rolling_origin_splits(feat, n_splits=5)
    train_df, test_df = splits[-1]

    test_start = test_df["timestamp_hour"].min()
    test_end = test_df["timestamp_hour"].max()
    print(f"  Eval period: {test_start.date()} to {test_end.date()}")
    print(f"  Eval rows: {len(test_df):,}")

    # Train models on the training portion of last fold
    print("\n[2/6] Training models on last-fold training data...")
    models = {}
    predictions = {}

    for name, cls in MODEL_REGISTRY.items():
        model_type = name if name in ("xgboost", "elasticnet") else "xgboost"
        X_train, y_train = get_feature_matrix(train_df, model_type)
        X_test, y_test = get_feature_matrix(test_df, model_type)

        if name == "elasticnet":
            X_train, X_test = _align_columns(X_train, X_test)

        model = cls()
        model.fit(X_train, y_train)
        point, lower, upper = model.predict(X_test)

        models[name] = model
        predictions[name] = {
            "point": point,
            "lower": lower,
            "upper": upper,
            "y_true": y_test.values,
        }

    # Build report sections
    report_parts = []
    report_parts.append("# Forecast Evaluation Report\n")
    report_parts.append(f"**Eval period:** {test_start.date()} to {test_end.date()}\n")
    report_parts.append(f"**Zones:** {len(top_zones)} (top by volume)\n")
    report_parts.append(f"**Eval rows:** {len(test_df):,}\n")

    # Section 1: Aggregate metrics
    print("\n[3/6] Computing aggregate metrics...")
    report_parts.append(_section_aggregate(predictions))

    # Section 2: Per-zone breakdown
    print("[4/6] Computing per-zone breakdown...")
    report_parts.append(_section_per_zone(predictions, test_df))

    # Section 3: Interval calibration
    print("[5/6] Checking interval calibration...")
    report_parts.append(_section_interval_calibration(predictions))

    # Section 4: 2024 baseline benchmark
    print("[6/6] Computing 2024 baseline benchmark...")
    report_parts.append(_section_2024_benchmark(test_df, db_path))

    report = "\n".join(report_parts)

    # Save report
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    report_path = EVAL_DIR / "forecast_eval.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"\nReport saved to {report_path}")

    return report


def _section_aggregate(predictions: dict) -> str:
    """Aggregate metrics comparison table."""
    lines = ["## 1. Aggregate Model Comparison\n"]
    lines.append("| Model | MAE | RMSE | MAPE | Coverage |")
    lines.append("|-------|-----|------|------|----------|")

    baseline_mae = None
    for name, pred in predictions.items():
        y = pred["y_true"]
        p = pred["point"]
        mae = np.mean(np.abs(y - p))
        rmse = np.sqrt(np.mean((y - p) ** 2))
        nonzero = y > 0
        if nonzero.sum() > 0:
            mape = np.mean(np.abs((y[nonzero] - p[nonzero]) / y[nonzero])) * 100
        else:
            mape = 0
        coverage = ((y >= pred["lower"]) & (y <= pred["upper"])).mean() * 100

        if name == "baseline":
            baseline_mae = mae
            suffix = ""
        else:
            improvement = (baseline_mae - mae) / baseline_mae * 100
            suffix = f" ({improvement:+.1f}%)"

        lines.append(f"| {name} | {mae:.1f} | {rmse:.1f} | {mape:.1f}% | {coverage:.1f}%{suffix} |")

    lines.append("")
    return "\n".join(lines)


def _section_per_zone(predictions: dict, test_df: pd.DataFrame) -> str:
    """Per-zone MAE breakdown: where XGBoost wins vs where baseline wins."""
    lines = ["## 2. Per-Zone Performance\n"]

    zone_ids = test_df["zone_id"].values
    unique_zones = sorted(test_df["zone_id"].unique())

    baseline_p = predictions["baseline"]["point"]
    xgb_p = predictions["xgboost"]["point"]
    y = predictions["baseline"]["y_true"]

    zone_results = []
    for zid in unique_zones:
        mask = zone_ids == zid
        if mask.sum() == 0:
            continue
        b_mae = np.mean(np.abs(y[mask] - baseline_p[mask]))
        x_mae = np.mean(np.abs(y[mask] - xgb_p[mask]))
        mean_demand = y[mask].mean()
        zone_results.append(
            {
                "zone_id": zid,
                "mean_demand": mean_demand,
                "baseline_mae": b_mae,
                "xgboost_mae": x_mae,
                "improvement_pct": (b_mae - x_mae) / b_mae * 100 if b_mae > 0 else 0,
            }
        )

    zdf = pd.DataFrame(zone_results).sort_values("improvement_pct", ascending=False)

    # Top 10 where XGBoost improves most
    lines.append("### XGBoost improves most over baseline\n")
    lines.append("| Zone | Mean Demand | Baseline MAE | XGBoost MAE | Improvement |")
    lines.append("|------|------------|-------------|------------|-------------|")
    for _, r in zdf.head(10).iterrows():
        lines.append(
            f"| {int(r.zone_id)} | {r.mean_demand:.0f} | {r.baseline_mae:.1f} "
            f"| {r.xgboost_mae:.1f} | {r.improvement_pct:+.1f}% |"
        )

    # Zones where baseline still wins
    baseline_wins = zdf[zdf["improvement_pct"] < 0]
    lines.append(f"\n### Zones where baseline still wins: {len(baseline_wins)} / {len(zdf)}\n")
    if len(baseline_wins) > 0:
        lines.append("| Zone | Mean Demand | Baseline MAE | XGBoost MAE | Difference |")
        lines.append("|------|------------|-------------|------------|------------|")
        for _, r in baseline_wins.head(10).iterrows():
            lines.append(
                f"| {int(r.zone_id)} | {r.mean_demand:.0f} | {r.baseline_mae:.1f} "
                f"| {r.xgboost_mae:.1f} | {r.improvement_pct:+.1f}% |"
            )
    else:
        lines.append("XGBoost beats baseline on every zone.")

    lines.append("")
    return "\n".join(lines)


def _section_interval_calibration(predictions: dict) -> str:
    """Check if 90% prediction intervals actually cover ~90% of actuals."""
    lines = ["## 3. Prediction Interval Calibration\n"]
    lines.append("Target coverage: 90%\n")
    lines.append("| Model | Overall Coverage | Under-coverage? |")
    lines.append("|-------|-----------------|-----------------|")

    for name, pred in predictions.items():
        y = pred["y_true"]
        coverage = ((y >= pred["lower"]) & (y <= pred["upper"])).mean() * 100
        status = "OK" if 85 <= coverage <= 95 else "WARN"
        lines.append(f"| {name} | {coverage:.1f}% | {status} |")

    # Interval width analysis
    lines.append("\n### Average Interval Width\n")
    lines.append("| Model | Mean Width | Median Width | Width / Mean Demand |")
    lines.append("|-------|-----------|-------------|-------------------|")

    for name, pred in predictions.items():
        width = pred["upper"] - pred["lower"]
        mean_demand = pred["y_true"].mean()
        lines.append(
            f"| {name} | {width.mean():.1f} | {np.median(width):.1f} "
            f"| {width.mean() / mean_demand:.2f} |"
        )

    lines.append("")
    return "\n".join(lines)


def _section_2024_benchmark(test_df: pd.DataFrame, db_path=None) -> str:
    """Compare against 2024 baselines: what would naive 2024 predict for 2025?"""
    lines = ["## 4. 2024 Baseline Benchmark\n"]
    lines.append(
        "How well would 2024 averages predict 2025 demand? "
        "This measures the regime shift from congestion pricing.\n"
    )

    baseline_2024 = load_baseline_2024(db_path)
    if baseline_2024.empty:
        lines.append("*2024 baseline data not available.*\n")
        return "\n".join(lines)

    # Match test_df rows to 2024 baselines by (zone_id, day_of_week, hour)
    test_matched = test_df[["zone_id", "timestamp_hour", "trip_count"]].copy()
    test_matched["day_of_week"] = test_matched["timestamp_hour"].dt.dayofweek
    test_matched["hour"] = test_matched["timestamp_hour"].dt.hour

    # Map pandas dayofweek (0=Mon) to DuckDB dow (0=Sun)
    # DuckDB: 0=Sun, 1=Mon, ..., 6=Sat
    # Pandas: 0=Mon, 1=Tue, ..., 6=Sun
    dow_map = {0: 1, 1: 2, 2: 3, 3: 4, 4: 5, 5: 6, 6: 0}
    test_matched["pickup_day_of_week"] = test_matched["day_of_week"].map(dow_map)

    merged = test_matched.merge(
        baseline_2024[["zone_id", "pickup_day_of_week", "pickup_hour", "avg_trip_count"]],
        left_on=["zone_id", "pickup_day_of_week", "hour"],
        right_on=["zone_id", "pickup_day_of_week", "pickup_hour"],
        how="inner",
    )

    if merged.empty:
        lines.append("*No matching rows between test set and 2024 baselines.*\n")
        return "\n".join(lines)

    y_true = merged["trip_count"].values
    y_2024 = merged["avg_trip_count"].values

    mae_2024 = np.mean(np.abs(y_true - y_2024))
    rmse_2024 = np.sqrt(np.mean((y_true - y_2024) ** 2))
    bias = np.mean(y_2024 - y_true)

    lines.append("- **2024 avg as predictor for 2025 test period:**")
    lines.append(f"  - MAE: {mae_2024:.1f}")
    lines.append(f"  - RMSE: {rmse_2024:.1f}")
    lines.append(f"  - Bias: {bias:+.1f} (positive = 2024 overestimates 2025)")
    lines.append("")

    if bias > 0:
        lines.append(
            "Positive bias suggests 2025 demand in this period is **lower** "
            "than 2024 same-period averages, possibly reflecting congestion pricing effects."
        )
    else:
        lines.append(
            "Negative bias suggests 2025 demand in this period is **higher** "
            "than 2024 same-period averages."
        )

    lines.append("")
    return "\n".join(lines)


def _align_columns(X_train: pd.DataFrame, X_test: pd.DataFrame):
    """Align one-hot encoded columns between train and test sets."""
    all_cols = sorted(set(X_train.columns) | set(X_test.columns))
    X_train = X_train.reindex(columns=all_cols, fill_value=0)
    X_test = X_test.reindex(columns=all_cols, fill_value=0)
    return X_train, X_test


if __name__ == "__main__":
    report = run_evaluation()
    print("\n" + report)
