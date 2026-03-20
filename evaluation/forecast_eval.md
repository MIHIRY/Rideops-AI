# Forecast Evaluation Report

**Eval period:** 2025-08-31 to 2025-11-30

**Zones:** 50 (top by volume)

**Eval rows:** 110,400

## 1. Aggregate Model Comparison

| Model | MAE | RMSE | MAPE | Coverage |
|-------|-----|------|------|----------|
| baseline | 21.4 | 38.8 | 34.0% | 89.7% |
| xgboost | 14.2 | 24.4 | 23.0% | 90.0% (+33.6%) |
| elasticnet | 16.8 | 27.8 | 34.2% | 88.9% (+21.3%) |

## 2. Per-Zone Performance

### XGBoost improves most over baseline

| Zone | Mean Demand | Baseline MAE | XGBoost MAE | Improvement |
|------|------------|-------------|------------|-------------|
| 246 | 110 | 28.1 | 15.8 | +43.7% |
| 231 | 84 | 19.4 | 11.4 | +41.2% |
| 237 | 268 | 43.8 | 25.8 | +41.2% |
| 107 | 111 | 22.5 | 13.6 | +39.7% |
| 170 | 154 | 26.6 | 16.3 | +38.9% |
| 90 | 88 | 19.0 | 11.6 | +38.8% |
| 161 | 248 | 48.0 | 29.6 | +38.5% |
| 234 | 154 | 27.5 | 17.0 | +38.3% |
| 163 | 148 | 27.0 | 16.8 | +37.8% |
| 233 | 61 | 14.2 | 8.8 | +37.5% |

### Zones where baseline still wins: 0 / 50

XGBoost beats baseline on every zone.

## 3. Prediction Interval Calibration

Target coverage: 90%

| Model | Overall Coverage | Under-coverage? |
|-------|-----------------|-----------------|
| baseline | 89.7% | OK |
| xgboost | 90.0% | OK |
| elasticnet | 88.9% | OK |

### Average Interval Width

| Model | Mean Width | Median Width | Width / Mean Demand |
|-------|-----------|-------------|-------------------|
| baseline | 88.4 | 100.0 | 0.84 |
| xgboost | 59.4 | 45.7 | 0.56 |
| elasticnet | 68.9 | 75.5 | 0.65 |

## 4. 2024 Baseline Benchmark

How well would 2024 averages predict 2025 demand? This measures the regime shift from congestion pricing.

- **2024 avg as predictor for 2025 test period:**
  - MAE: 23.2
  - RMSE: 38.5
  - Bias: -16.8 (positive = 2024 overestimates 2025)

Negative bias suggests 2025 demand in this period is **higher** than 2024 same-period averages.
