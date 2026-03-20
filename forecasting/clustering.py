"""Zone clustering for demand archetypes.

Groups zones into demand archetypes based on their hourly demand profiles.
Uses post-policy data only (2025 Jan 5+) for operationally relevant patterns.

Clusters are characterized by peak hours, weekday/weekend ratios, and
temporal shape. Uses K-Means on normalized 24h profiles with silhouette
score to select optimal k.

Writes results to DuckDB zone_clusters table.
"""

from datetime import UTC, datetime

import duckdb
import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from forecasting.config import DB_PATH, MODELS_DIR, TOP_N_ZONES

# Clustering config
K_RANGE = range(3, 9)  # Test k=3 to k=8
RANDOM_STATE = 42

# Zone quality thresholds
MIN_MEAN_DEMAND = 1.0  # Exclude zones with avg < 1 trip/hour
MAX_ZERO_SHARE = 0.5  # Exclude zones with > 50% zero-demand hours


def build_zone_profiles(db_path=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build average hourly demand profiles per zone from post-policy data.

    Uses only top N zones (by trip volume) for meaningful demand patterns.

    Returns:
        profiles: DataFrame with zone_id and 24 hourly columns (hour_0..hour_23)
        quality: DataFrame with zone quality metrics
    """
    db_path = str(db_path or DB_PATH)
    con = duckdb.connect(db_path, read_only=True)

    # Get top zones by volume (same as forecasting pipeline)
    top_zones_path = MODELS_DIR / "top_zones.joblib"
    if top_zones_path.exists():
        top_zones = joblib.load(top_zones_path)
        print(f"  Using saved top {len(top_zones)} zones")
    else:
        top_zones_df = con.execute(f"""
            SELECT zone_id, SUM(trip_count) as total
            FROM hourly_zone_demand
            GROUP BY zone_id
            ORDER BY total DESC
            LIMIT {TOP_N_ZONES}
        """).df()
        top_zones = top_zones_df["zone_id"].tolist()
        print(f"  Computed top {len(top_zones)} zones by volume")

    zone_list = ", ".join(str(z) for z in top_zones)
    df = con.execute(f"""
        SELECT
            zone_id,
            pickup_hour,
            is_weekend,
            trip_count
        FROM hourly_zone_demand
        WHERE is_post_congestion_pricing = true
          AND zone_id IN ({zone_list})
        ORDER BY zone_id, timestamp_hour
    """).df()
    con.close()

    print(f"  Loaded {len(df):,} post-policy hourly rows ({len(top_zones)} zones)")

    # Quality metrics per zone
    quality = (
        df.groupby("zone_id")
        .agg(
            mean_demand=("trip_count", "mean"),
            zero_share=("trip_count", lambda x: (x == 0).mean()),
            total_hours=("trip_count", "count"),
            active_hours=("trip_count", lambda x: (x > 0).sum()),
        )
        .reset_index()
    )
    quality["active_share"] = quality["active_hours"] / quality["total_hours"]

    # Build 24h average profiles (weekday and weekend combined)
    profiles = df.groupby(["zone_id", "pickup_hour"])["trip_count"].mean().unstack(fill_value=0)
    profiles.columns = [f"hour_{h}" for h in profiles.columns]
    profiles = profiles.reset_index()

    return profiles, quality


def filter_zones(
    profiles: pd.DataFrame,
    quality: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, list[int]]:
    """Filter out noisy zones that would distort clustering.

    Returns filtered profiles, quality df, and list of excluded zone_ids.
    """
    excluded_mean = quality[quality["mean_demand"] < MIN_MEAN_DEMAND]["zone_id"].tolist()
    excluded_zero = quality[quality["zero_share"] > MAX_ZERO_SHARE]["zone_id"].tolist()
    excluded = sorted(set(excluded_mean + excluded_zero))

    profiles_clean = profiles[~profiles["zone_id"].isin(excluded)].copy()
    quality_clean = quality[~quality["zone_id"].isin(excluded)].copy()

    return profiles_clean, quality_clean, excluded


def find_optimal_k(X_scaled: np.ndarray) -> tuple[int, dict[int, float]]:
    """Find optimal k using silhouette score.

    Returns best k and dict of k -> silhouette_score.
    """
    from sklearn.metrics import silhouette_score

    scores = {}
    for k in K_RANGE:
        km = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=10)
        labels = km.fit_predict(X_scaled)
        scores[k] = silhouette_score(X_scaled, labels)

    best_k = max(scores, key=scores.get)
    return best_k, scores


def label_archetype(
    centroid_raw: np.ndarray,
    weekday_weekend_ratio: float,
    all_centroids_raw: np.ndarray,
) -> str:
    """Assign a human-readable archetype label based on raw centroid shape.

    Expects the inverse-transformed (raw scale) centroid, not the scaled one.
    Uses peak hour, time-of-day ratios, relative magnitude, and weekday/weekend ratio.
    """
    peak_hour = int(np.argmax(centroid_raw))
    morning = centroid_raw[7:10].mean()  # 7-9am
    evening = centroid_raw[17:21].mean()  # 5-8pm
    night = (centroid_raw[22:24].mean() + centroid_raw[0:4].mean()) / 2  # 10pm-3am
    midday = centroid_raw[11:15].mean()  # 11am-2pm

    # Relative magnitude: is this a high-demand cluster?
    max_peak = max(c.max() for c in all_centroids_raw)
    is_high_volume = centroid_raw.max() > max_peak * 0.6

    # Night ratio: how much activity happens late night vs daytime
    daytime_avg = centroid_raw[8:20].mean()
    night_ratio = night / daytime_avg if daytime_avg > 0 else 0

    # Classify by temporal shape
    if peak_hour >= 22 or peak_hour <= 3 or night_ratio > 1.2:
        return "nightlife_entertainment"
    elif is_high_volume and evening > morning * 1.2:
        return "high_volume_hub"
    elif peak_hour <= 9 and morning > evening * 1.2:
        return "morning_commute"
    elif morning > midday * 0.85 and evening > midday * 0.85:
        return "dual_peak_commuter"
    elif weekday_weekend_ratio < 0.85:
        return "weekend_leisure"
    elif midday > morning and midday > evening:
        return "midday_commercial"
    elif evening > morning * 1.2:
        return "steady_commercial"
    else:
        return "mixed_activity"


def run_clustering(db_path=None) -> pd.DataFrame:
    """Full clustering pipeline: profiles -> filter -> normalize -> cluster -> save.

    Returns DataFrame with zone_id, cluster_id, archetype, and profile data.
    """
    db_path = db_path or DB_PATH
    print("=== Zone Clustering ===\n")

    # 1. Build profiles
    print("[1/5] Building zone demand profiles (post-policy only)...")
    profiles, quality = build_zone_profiles(db_path)
    print(f"  Zones with profiles: {len(profiles)}")

    # 2. Quality filter
    print("\n[2/5] Filtering noisy zones...")
    profiles_clean, quality_clean, excluded = filter_zones(profiles, quality)
    if excluded:
        print(f"  Excluded {len(excluded)} zones: {excluded}")
        for zid in excluded:
            q = quality[quality["zone_id"] == zid].iloc[0]
            print(f"    Zone {zid}: mean_demand={q.mean_demand:.1f}, zero_share={q.zero_share:.1%}")
    else:
        print("  No zones excluded (all passed quality checks)")
    print(f"  Zones for clustering: {len(profiles_clean)}")

    # 3. Normalize profiles (cluster by shape, not magnitude)
    print("\n[3/5] Normalizing and finding optimal k...")
    hour_cols = [c for c in profiles_clean.columns if c.startswith("hour_")]
    X_raw = profiles_clean[hour_cols].values

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_raw)

    best_k, scores = find_optimal_k(X_scaled)
    print(f"  Silhouette scores: {', '.join(f'k={k}: {s:.3f}' for k, s in scores.items())}")
    print(f"  Best k: {best_k}")

    # 4. Fit final K-Means
    print(f"\n[4/5] Fitting K-Means with k={best_k}...")
    kmeans = KMeans(n_clusters=best_k, random_state=RANDOM_STATE, n_init=10)
    cluster_labels = kmeans.fit_predict(X_scaled)

    profiles_clean = profiles_clean.copy()
    profiles_clean["cluster_id"] = cluster_labels

    # Compute weekday/weekend ratio per zone for archetype labeling
    zone_ids = profiles_clean["zone_id"].tolist()
    zone_list = ", ".join(str(z) for z in zone_ids)
    db_path_str = str(db_path)
    con = duckdb.connect(db_path_str, read_only=True)
    ww_ratio = con.execute(f"""
        SELECT
            zone_id,
            AVG(CASE WHEN is_weekend THEN trip_count END) /
            NULLIF(AVG(CASE WHEN NOT is_weekend THEN trip_count END), 0)
            AS weekend_weekday_ratio
        FROM hourly_zone_demand
        WHERE is_post_congestion_pricing = true
          AND zone_id IN ({zone_list})
        GROUP BY zone_id
    """).df()
    con.close()

    profiles_clean = profiles_clean.merge(ww_ratio, on="zone_id", how="left")
    profiles_clean["weekend_weekday_ratio"] = profiles_clean["weekend_weekday_ratio"].fillna(1.0)

    # Inverse-transform centroids back to raw scale for labeling
    centroids_raw = scaler.inverse_transform(kmeans.cluster_centers_)

    # Label archetypes
    for cid in range(best_k):
        centroid_raw = centroids_raw[cid]
        mask = profiles_clean["cluster_id"] == cid
        avg_ww = profiles_clean.loc[mask, "weekend_weekday_ratio"].mean()
        label = label_archetype(centroid_raw, avg_ww, centroids_raw)
        profiles_clean.loc[mask, "archetype"] = label

    # Print cluster summary
    for cid in range(best_k):
        cluster = profiles_clean[profiles_clean["cluster_id"] == cid]
        archetype = cluster["archetype"].iloc[0]
        centroid_raw = centroids_raw[cid]
        peak_hour = int(np.argmax(centroid_raw))
        zone_list = sorted(cluster["zone_id"].tolist())
        print(f"  Cluster {cid} ({archetype}): {len(cluster)} zones, peak hour={peak_hour}")
        print(f"    Zones: {zone_list}")

    # Merge quality metrics
    output = profiles_clean.merge(
        quality_clean[["zone_id", "mean_demand", "zero_share", "active_share"]],
        on="zone_id",
        how="left",
    )
    output["clustered_at"] = datetime.now(UTC).isoformat()

    # 5. Save artifacts and write to DuckDB
    print("\n[5/5] Saving artifacts and writing to DuckDB...")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    artifacts = {
        "kmeans": kmeans,
        "scaler": scaler,
        "best_k": best_k,
        "silhouette_scores": scores,
        "hour_columns": hour_cols,
        "excluded_zones": excluded,
    }
    artifact_path = MODELS_DIR / "clustering_artifacts.joblib"
    joblib.dump(artifacts, artifact_path)
    print(f"  Saved clustering artifacts -> {artifact_path}")

    _write_to_duckdb(output, str(db_path))

    return output


def _write_to_duckdb(df: pd.DataFrame, db_path: str) -> None:
    """Write cluster results to DuckDB."""
    con = duckdb.connect(db_path)
    con.execute("DROP TABLE IF EXISTS zone_clusters")
    con.execute("CREATE TABLE zone_clusters AS SELECT * FROM df")
    row_count = con.execute("SELECT COUNT(*) FROM zone_clusters").fetchone()[0]
    print(f"  zone_clusters table: {row_count} rows")
    con.close()


if __name__ == "__main__":
    run_clustering()
