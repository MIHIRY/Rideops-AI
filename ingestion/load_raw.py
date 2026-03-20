"""Load raw Parquet and CSV files into DuckDB tables.

Creates separate tables per year (raw_trips_2024, raw_trips_2025) using
union_by_name=true to handle schema differences (e.g. cbd_congestion_fee
only exists in 2025 data — filled with NULL for 2024).
"""

from pathlib import Path

import duckdb

from ingestion.config import DB_PATH, RAW_DIR, YEARS_CONFIG


def get_connection(db_path: Path | None = None) -> duckdb.DuckDBPyConnection:
    """Get a DuckDB connection."""
    return duckdb.connect(str(db_path or DB_PATH))


def load_year_table(year: int, parquet_dir: Path | None = None, db_path: Path | None = None) -> int:
    """Load all Parquet files for a single year into raw_trips_{year}.

    Uses union_by_name=true so columns present in some months but not others
    (like cbd_congestion_fee) are filled with NULL automatically.
    """
    parquet_dir = parquet_dir or RAW_DIR
    db_path = db_path or DB_PATH

    glob_pattern = str(parquet_dir / f"yellow_tripdata_{year}-*.parquet").replace("\\", "/")
    table_name = f"raw_trips_{year}"

    con = get_connection(db_path)
    con.execute(f"""
        CREATE OR REPLACE TABLE {table_name} AS
        SELECT * FROM read_parquet('{glob_pattern}', union_by_name=true)
    """)

    row_count = con.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
    print(f"  Loaded {table_name}: {row_count:,} rows")

    con.close()
    return row_count


def load_all(
    years: dict[int, list[int]] | None = None,
    parquet_dir: Path | None = None,
    db_path: Path | None = None,
) -> dict[str, int]:
    """Load all year tables. Returns dict of table_name -> row_count."""
    if years is None:
        years = YEARS_CONFIG

    results = {}
    for year in sorted(years.keys()):
        table_name = f"raw_trips_{year}"
        row_count = load_year_table(year, parquet_dir, db_path)
        results[table_name] = row_count

    return results


def load_zone_lookup(
    csv_path: Path | None = None,
    db_path: Path | None = None,
) -> int:
    """Load taxi zone lookup CSV into raw_zones table."""
    csv_path = csv_path or (RAW_DIR / "taxi_zone_lookup.csv")
    db_path = db_path or DB_PATH

    csv_str = str(csv_path).replace("\\", "/")

    con = get_connection(db_path)
    con.execute(f"""
        CREATE OR REPLACE TABLE raw_zones AS
        SELECT * FROM read_csv_auto('{csv_str}')
    """)

    row_count = con.execute("SELECT COUNT(*) FROM raw_zones").fetchone()[0]
    print(f"  Loaded raw_zones: {row_count:,} rows")

    con.close()
    return row_count


if __name__ == "__main__":
    print("=== Loading Raw Data into DuckDB ===\n")
    print(f"Database: {DB_PATH}\n")
    print("[1/2] Trip tables by year")
    results = load_all()
    for table, count in results.items():
        print(f"  {table}: {count:,} rows")
    print("\n[2/2] Zone lookup")
    load_zone_lookup()
    print("\nDone.")
