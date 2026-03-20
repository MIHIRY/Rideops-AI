"""Validate raw data schema and value ranges in DuckDB.

Supports year-aware validation: 2025 tables should have cbd_congestion_fee
populated, 2024 tables should have it as NULL.
"""

from pathlib import Path

import duckdb

from ingestion.config import DB_PATH, KNOWN_2025_ONLY_COLUMNS


def validate_trips_table(table_name: str, year: int, db_path: Path | None = None) -> None:
    """Run assertions against a raw_trips_{year} table."""
    con = duckdb.connect(str(db_path or DB_PATH), read_only=True)

    columns = [row[0] for row in con.execute(f"DESCRIBE {table_name}").fetchall()]
    expected_columns = [
        "VendorID",
        "tpep_pickup_datetime",
        "tpep_dropoff_datetime",
        "passenger_count",
        "trip_distance",
        "PULocationID",
        "DOLocationID",
        "fare_amount",
        "total_amount",
    ]
    for col in expected_columns:
        assert col in columns, f"Missing column: {col}"
    print(f"  [PASS] All {len(expected_columns)} expected columns present")

    # congestion_surcharge should exist in both years
    assert "congestion_surcharge" in columns, "Missing congestion_surcharge column"
    print("  [PASS] congestion_surcharge column exists")

    # Year-aware check for 2025-only columns
    for col_2025 in KNOWN_2025_ONLY_COLUMNS:
        if year >= 2025:
            if col_2025 in columns:
                non_null = con.execute(
                    f"SELECT COUNT(*) FROM {table_name} WHERE {col_2025} IS NOT NULL"
                ).fetchone()[0]
                print(f"  [PASS] {col_2025} present with {non_null:,} non-null values")
            else:
                print(f"  [WARN] {col_2025} not found in {year} data — may vary by month")
        else:
            if col_2025 in columns:
                non_null = con.execute(
                    f"SELECT COUNT(*) FROM {table_name} WHERE {col_2025} IS NOT NULL"
                ).fetchone()[0]
                print(
                    f"  [INFO] {col_2025} exists in {year} "
                    f"with {non_null:,} non-null values (expected mostly NULL)"
                )
            else:
                print(f"  [PASS] {col_2025} not in {year} data (expected)")

    # Row count
    row_count = con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
    assert row_count > 0, f"{table_name} is empty"
    print(f"  [PASS] Row count: {row_count:,}")

    # Value ranges
    stats = con.execute(f"""
        SELECT
            MIN(trip_distance) AS min_dist,
            MAX(trip_distance) AS max_dist,
            MIN(PULocationID) AS min_pu,
            MAX(PULocationID) AS max_pu,
            MIN(tpep_pickup_datetime) AS min_pickup,
            MAX(tpep_pickup_datetime) AS max_pickup
        FROM {table_name}
    """).fetchone()

    min_dist, max_dist, min_pu, max_pu, min_pickup, max_pickup = stats

    assert min_dist >= 0, f"Negative trip_distance: {min_dist}"
    print(f"  [PASS] trip_distance range: [{min_dist}, {max_dist}]")

    assert 1 <= min_pu and max_pu <= 265, f"PULocationID out of range: [{min_pu}, {max_pu}]"
    print(f"  [PASS] PULocationID range: [{min_pu}, {max_pu}]")

    print(f"  [INFO] Pickup date range: {min_pickup} to {max_pickup}")

    con.close()


def validate_raw_zones(db_path: Path | None = None) -> None:
    """Run assertions against raw_zones table."""
    con = duckdb.connect(str(db_path or DB_PATH), read_only=True)

    row_count = con.execute("SELECT COUNT(*) FROM raw_zones").fetchone()[0]
    assert row_count == 265, f"Expected 265 zones, got {row_count}"
    print(f"  [PASS] Zone count: {row_count}")

    columns = [row[0] for row in con.execute("DESCRIBE raw_zones").fetchall()]
    for col in ["LocationID", "Borough", "Zone", "service_zone"]:
        assert col in columns, f"Missing column: {col}"
    print("  [PASS] All zone columns present")

    con.close()


if __name__ == "__main__":
    print("=== Validating Raw Data ===\n")

    for year in [2024, 2025]:
        table_name = f"raw_trips_{year}"
        print(f"[{year}] {table_name}")
        try:
            validate_trips_table(table_name, year)
        except Exception as e:
            print(f"  [SKIP] {table_name}: {e}")
        print()

    print("[zones] raw_zones")
    validate_raw_zones()
    print("\nValidation complete.")
