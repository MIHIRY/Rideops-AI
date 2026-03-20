# RideOps AI

An end-to-end data engineering and machine learning platform for NYC Yellow Taxi demand intelligence. Combines modern data stack tooling (DuckDB, dbt), ML forecasting with uncertainty quantification, anomaly detection, zone clustering, and an AI-powered analyst agent — all served through an interactive Streamlit dashboard.

Built on **85.6 million real trip records** (2024–2025) from the NYC Taxi & Limousine Commission, with a focus on the January 5, 2025 congestion pricing launch as a natural experiment for demand shift analysis.

---

## Architecture

```
NYC TLC Parquet Files (85.6M rows)
        │
        ▼
┌─────────────────┐
│    Ingestion     │  Python + DuckDB native Parquet reader
│  (Year-partitioned)  │  raw_trips_2024 (41.2M) + raw_trips_2025 (44.4M)
└────────┬────────┘
         ▼
┌─────────────────┐
│   dbt Pipeline   │  14 models, 80 tests, 0 warnings
│  Staging → Marts │  3 congestion comparison views
│    → Metrics     │  Dim/fact star schema + metric tables
└────────┬────────┘
         ▼
┌─────────────────────────────────────────┐
│              ML Layer                    │
│  Forecasting │ Anomaly Det. │ Clustering │
│  3 models    │ 81.8K flags  │ 3 archetypes│
│  2.5M preds  │ 9.9% rate    │ 50 zones    │
└────────┬────────────────────────────────┘
         ▼
┌────────────────────────────────────────────┐
│              Application Layer              │
│  8-page Streamlit App + AI Agent (Claude)   │
│  Choropleth maps, interactive filters,      │
│  natural language Q&A with SQL transparency │
└─────────────────────────────────────────────┘
```

## Key Results

| Metric | Value |
|--------|-------|
| Raw data ingested | 85,587,316 trips across 265 zones |
| dbt models | 14 (3 staging, 4 marts, 7 metrics) with 80 passing tests |
| Forecasting MAE | **10.2** (XGBoost) — 35.1% improvement over baseline |
| Prediction interval coverage | **91.6%** at 90% target (well-calibrated) |
| Anomalies detected | 81,875 (9.9% of observations) across 3 severity levels |
| Zone archetypes | 3 clusters covering 50 high-volume zones (92.4% of trips) |
| AI agent benchmark | **30/30** questions correct across 7 categories |
| Unit tests | 57 passing, plus 80 dbt tests |

---

## Features

### 1. Zone-Level Hourly Demand Forecasting
Three models trained with 5-fold rolling-origin cross-validation on the top 50 zones: **XGBoost** (MAE 10.2), **ElasticNet** (MAE 11.6), and a **same-hour-last-week baseline** (MAE 15.7). Feature set includes 5 lag features, 3 rolling means, 5 calendar features, and 4 Fourier seasonality terms. All models trained on 2025 post-congestion-pricing data only, with 2024 used exclusively as a benchmark baseline.

### 2. Probabilistic Forecasting with Prediction Intervals
XGBoost quantile regression (0.05, 0.50, 0.95) produces 90% prediction intervals with **91.6% empirical coverage**. ElasticNet uses residual bootstrapping. Intervals are visualized as shaded bands in the dashboard, letting operators distinguish expected variance from true anomalies.

### 3. Congestion Pricing Exploratory Analysis
Three comparison views for the January 5, 2025 policy launch — all explicitly labeled as exploratory, not causal:
- **Immediate Window**: Jan 1–4 vs Jan 6–14, 2025
- **Year-over-Year**: Jan 6–31, 2024 vs 2025 (matched by day-of-week and hour)
- **Zone Split**: Congestion zone (38 zones below 60th St) vs upper Manhattan vs outer boroughs

### 4. Borough & Airport Analytics
Daily and weekly demand trends by borough, with JFK (zone 132) and LaGuardia (zone 138) compared on pickups, fares, and tip amounts. Airport trips use pickup-first logic to avoid double-counting.

### 5. AI Analyst Agent
A natural-language chat interface powered by **Claude Sonnet 4.6** (Anthropic SDK with tool-use). Two tools:
- `query_database` — SQL against 13 whitelisted tables with 6-layer safety (blocked DDL/DML, blocked filesystem functions, blocked patterns, table whitelist, auto-LIMIT to 500 rows, read-only DuckDB connection)
- `create_chart` — generates Plotly visualizations inline

Benchmarked on 30 analytical questions across 7 categories (forecasting, prediction intervals, congestion, borough/airport, anomaly, clustering, safety) with **100% accuracy** and an average response time of 32 seconds.

### 6. Anomaly Detection
Dual-rule detection: prediction interval breach **or** z-score > 3 standard deviations (with a residual std floor of 1.0 to prevent false positives on low-variance zones). Flagged **81,875 anomalies** (9.9%) with three severity levels (mild 94.7%, moderate 3.3%, severe 2.0%) and direction labels (42.5K spikes, 39.3K drops).

### 7. Spatial Choropleth Maps
Interactive NYC taxi zone heatmaps using 263 zone boundaries with Plotly Mapbox:
- **Demand heatmap** — filterable by year, hour, and day type (YlOrRd color scale)
- **Policy change map** — pre vs post congestion pricing demand shift (RdBu diverging scale: blue = decrease, red = increase)

### 8. Zone Demand Archetypes
K-Means clustering on StandardScaler-normalized 24-hour demand profiles (post-policy, top 50 zones), with silhouette scoring for optimal k. Three archetypes discovered:
- **High-Volume Hubs** (15 zones) — airports, Penn Station, Midtown core; peak ~318 trips/hr at 6pm
- **Steady Commercial** (30 zones) — secondary business districts; gradual rise to ~114 trips/hr
- **Nightlife & Entertainment** (5 zones) — East Village, Greenwich Village, LES; peak ~225 trips/hr at 10pm

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Language | Python 3.11 |
| Package manager | [uv](https://github.com/astral-sh/uv) |
| Database | DuckDB (in-process OLAP) |
| Transformation | dbt-core + dbt-duckdb |
| ML | XGBoost, scikit-learn, ElasticNet, NumPy, Pandas |
| AI Agent | Anthropic Python SDK (Claude Sonnet 4.6) |
| Visualization | Plotly, Streamlit |
| CI/CD | GitHub Actions (lint + test + dbt) |
| Linting | Ruff |
| Testing | pytest (57 tests) + dbt test (80 tests) |

---

## Project Structure

```
rideops-ai/
├── ingestion/                  # Data download & DuckDB loading
│   ├── config.py               # TLC URLs, paths, year config
│   ├── download_tlc_data.py    # Streaming Parquet downloader
│   ├── load_raw.py             # Year-partitioned DuckDB loader
│   └── validate_schema.py      # Schema & data quality checks
│
├── dbt_project/                # dbt transformation layer
│   ├── models/
│   │   ├── staging/            # stg_trips_2024, stg_trips_2025, stg_trips_unioned, stg_zones
│   │   ├── marts/              # dim_zone, dim_date, fact_trips
│   │   └── metrics/            # hourly_zone_demand, 3 congestion views, airport, borough, baselines
│   ├── seeds/                  # congestion_zone_locations.csv, us_holidays.csv
│   └── macros/                 # is_congestion_zone.sql
│
├── forecasting/                # ML forecasting + anomaly + clustering
│   ├── config.py               # Model configs, hyperparams, CV settings
│   ├── data_prep.py            # Data loading, grid reindex, CV splits
│   ├── feature_engineering.py  # 17 features: lags, rolling, calendar, Fourier
│   ├── models_impl.py          # Baseline, XGBoost, ElasticNet implementations
│   ├── train.py                # 5-fold rolling-origin CV + final training
│   ├── predict.py              # Generate predictions → demand_forecasts table
│   ├── evaluate.py             # 4-section evaluation report
│   ├── anomaly.py              # Dual-rule anomaly detection → demand_anomalies table
│   ├── clustering.py           # K-Means zone archetypes → zone_clusters table
│   └── models/                 # Saved model artifacts (.joblib)
│
├── agent/                      # AI analyst agent
│   ├── config.py               # Model, table whitelist, paths
│   ├── safe_query.py           # 6-layer SQL safety validation
│   ├── agent.py                # Conversation loop with tool-use
│   ├── tools/                  # query_database + create_chart tool definitions
│   └── prompts/
│       └── system_prompt.txt   # Schema, rules, congestion language guidance
│
├── app/                        # Streamlit dashboard
│   ├── streamlit_app.py        # Entry point
│   ├── utils/db.py             # Shared DuckDB connection
│   └── pages/                  # 8 interactive pages
│       ├── 1_dashboard.py
│       ├── 2_congestion_analysis.py
│       ├── 3_forecasting.py
│       ├── 4_anomaly_detection.py
│       ├── 5_spatial.py
│       ├── 6_borough_airport.py
│       ├── 7_zone_clusters.py
│       └── 8_ai_assistant.py
│
├── evaluation/                 # Agent benchmark
│   ├── agent_benchmark.json    # 30 test questions, 7 categories
│   └── run_agent_benchmark.py  # Automated scoring
│
├── tests/                      # pytest suite (57 tests)
│   ├── test_safe_query.py      # SQL safety: 37 tests across all 6 layers
│   ├── test_ingestion.py       # Config & URL validation: 8 tests
│   └── test_forecasting.py     # Features, CV splits, leakage checks: 12 tests
│
├── scripts/
│   ├── run.py                  # Cross-platform task runner
│   └── download_geojson.py     # NYC taxi zone boundaries (263 zones)
│
├── .github/workflows/ci.yml   # GitHub Actions: lint + test + dbt
├── setup.ps1                   # Windows setup script
├── setup.sh                    # Unix/Mac setup script
├── pyproject.toml              # Dependencies & tool config
└── data/
    ├── raw/                    # Downloaded Parquet + CSV files
    ├── rideops.duckdb          # Analytical database
    └── taxi_zones.geojson      # 263 zone boundaries for choropleths
```

---

## Quick Start

### Prerequisites
- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager
- Anthropic API key (for AI assistant only)

### Automated Setup

**Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
```

**Mac/Linux:**
```bash
bash setup.sh
```

### Manual Setup

```bash
# 1. Install dependencies
uv sync --extra dev

# 2. Download raw TLC data (2024 + 2025)
python -m ingestion.download_tlc_data

# 3. Load into DuckDB
python scripts/run.py ingest

# 4. Run dbt pipeline
python scripts/run.py dbt

# 5. Train models + anomaly detection + clustering
python scripts/run.py train

# 6. Download zone boundaries for maps
python scripts/run.py geojson

# 7. Launch dashboard
python scripts/run.py app
```

### Environment Variables

Create a `.env` file in the project root:
```
ANTHROPIC_API_KEY=sk-ant-...
```
Only required for the AI Assistant page. All other features work without it.

---

## Task Runner

```bash
python scripts/run.py <command>
```

| Command | Description |
|---------|-------------|
| `setup` | Full pipeline: deps, ingest, dbt, train, geojson |
| `ingest` | Load raw Parquet into DuckDB |
| `dbt` | Run dbt deps + build |
| `train` | Train forecasting, predict, anomaly detect, cluster |
| `app` | Launch Streamlit dashboard |
| `test` | Run pytest suite |
| `lint` | Run ruff check + format |
| `geojson` | Download taxi zone GeoJSON |

---

## Data Pipeline

### Ingestion
- Downloads NYC TLC Yellow Taxi trip Parquet files (2024: 12 months, 2025: 11 months)
- Loads into **separate DuckDB tables** per year (`raw_trips_2024`, `raw_trips_2025`) using `union_by_name=true` to handle schema differences (e.g., `cbd_congestion_fee` exists only in 2025)
- Zone lookup table: 265 taxi zones with borough and service zone

### dbt Transformation

**Staging** (3 models):
- `stg_trips_2024` / `stg_trips_2025` — snake_case columns, garbage date filtering, year tagging
- `stg_trips_unioned` — UNION ALL with computed fields (trip duration, pickup hour, is_weekend, is_post_congestion_pricing)

**Marts** (4 models):
- `dim_zone` — 265 zones with borough, is_congestion_zone flag (38 zones below 60th St)
- `dim_date` — 2024–2025 date spine with holidays, congestion analysis windows
- `fact_trips` — explicit column list, surrogate key, data_regime (pre_policy / transition / post_policy)

**Metrics** (7 models):
- `hourly_zone_demand` — core ML table: trip count by zone/hour/date
- `daily_borough_demand` — borough-level daily aggregation
- `airport_trip_summary` — JFK vs LaGuardia daily (pickup-first logic)
- `weekday_hour_baselines` — 2024-only averages for benchmarking
- 3 congestion comparison views (immediate window, YoY, zone split)

---

## SQL Safety

The AI agent enforces **6 layers of defense** before any query reaches DuckDB:

| Layer | What It Does |
|-------|-------------|
| 1. Blocked Keywords | Rejects DDL/DML: DROP, CREATE, INSERT, DELETE, ALTER, etc. |
| 2. Blocked Functions | Rejects filesystem access: read_parquet, read_csv, glob, etc. |
| 3. Blocked Patterns | Rejects multi-statement, SQL comments, file paths |
| 4. Table Whitelist | Only 13 pre-approved tables (CTE aliases auto-allowed) |
| 5. Auto-LIMIT | Appends `LIMIT 500` if missing |
| 6. Read-Only Connection | `duckdb.connect(db_path, read_only=True)` |

---

## Testing

```bash
# Unit tests
python scripts/run.py test

# Lint
python scripts/run.py lint

# dbt tests (run as part of dbt build)
python scripts/run.py dbt
```

**Test breakdown:**
- `test_safe_query.py` — 37 tests: blocked keywords (13), blocked functions (6), blocked patterns (7), table whitelist with CTE handling (5), auto-LIMIT (3), valid queries (3)
- `test_ingestion.py` — 8 tests: config validation, URL construction
- `test_forecasting.py` — 12 tests: feature engineering, feature matrix extraction, rolling-origin CV (temporal leakage check, expanding window verification)
- dbt — 80 tests: source freshness, not_null, accepted_values, relationships, unique constraints

---

## CI/CD

GitHub Actions pipeline (`.github/workflows/ci.yml`) runs on every push and PR to `main`:

1. **Lint** — ruff check + format verification
2. **Test** — pytest suite (57 tests)
3. **dbt** — downloads 1 month of test data, runs full ingestion + dbt build + dbt test

---

## Data Source

NYC Taxi & Limousine Commission (TLC) Trip Record Data:
- **Dataset**: Yellow Taxi Trip Records
- **Period**: January 2024 – November 2025
- **Format**: Apache Parquet
- **Source**: [NYC TLC Trip Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)
- **Zone Boundaries**: [NYC Taxi Zones GeoJSON](https://github.com/SIZMW/nyc-taxi-vis)

---
