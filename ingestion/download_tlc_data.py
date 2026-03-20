"""Download NYC TLC Yellow Taxi trip data (Parquet) and zone lookup CSV."""

from pathlib import Path

import requests

from ingestion.config import RAW_DIR, TLC_BASE_URL, YEARS_CONFIG, ZONE_LOOKUP_URL


def download_file(url: str, output_path: Path, chunk_size: int = 8192) -> Path:
    """Stream-download a file. Skip if it already exists (idempotent)."""
    if output_path.exists():
        size_mb = output_path.stat().st_size / (1024 * 1024)
        print(f"  Already exists: {output_path.name} ({size_mb:.1f} MB) — skipping")
        return output_path

    output_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"  Downloading {url} ...")

    resp = requests.get(url, stream=True, timeout=120)
    resp.raise_for_status()

    total = int(resp.headers.get("content-length", 0))
    downloaded = 0

    with open(output_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=chunk_size):
            f.write(chunk)
            downloaded += len(chunk)
            if total:
                pct = downloaded / total * 100
                print(f"\r  {downloaded / 1e6:.1f} / {total / 1e6:.1f} MB ({pct:.0f}%)", end="")

    print(f"\n  Saved: {output_path} ({downloaded / 1e6:.1f} MB)")
    return output_path


def download_monthly_parquet(
    years: dict[int, list[int]] | None = None,
    output_dir: Path | None = None,
) -> list[Path]:
    """Download Yellow Taxi Parquet files for given years/months.

    Args:
        years: Mapping of year -> list of months. Defaults to YEARS_CONFIG.
        output_dir: Directory to save files. Defaults to data/raw/.
    """
    if years is None:
        years = YEARS_CONFIG
    if output_dir is None:
        output_dir = RAW_DIR

    paths = []
    for year, months in sorted(years.items()):
        print(f"\n  Year {year}: months {months}")
        for month in months:
            filename = f"yellow_tripdata_{year}-{month:02d}.parquet"
            url = f"{TLC_BASE_URL}/{filename}"
            path = download_file(url, output_dir / filename)
            paths.append(path)

    return paths


def download_zone_lookup(output_path: Path | None = None) -> Path:
    """Download the taxi zone lookup CSV (265 zones)."""
    if output_path is None:
        output_path = RAW_DIR / "taxi_zone_lookup.csv"
    return download_file(ZONE_LOOKUP_URL, output_path)


if __name__ == "__main__":
    print("=== Downloading NYC TLC Yellow Taxi Data ===\n")
    print("[1/2] Monthly Parquet files")
    parquet_files = download_monthly_parquet()
    print("\n[2/2] Zone lookup CSV")
    zone_file = download_zone_lookup()
    print(f"\nDone. Files in: {RAW_DIR}")
