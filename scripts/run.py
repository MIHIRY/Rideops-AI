"""Cross-platform task runner for RideOps AI.

Usage:
    python scripts/run.py setup    — Full setup (deps, ingest, dbt, train, geojson)
    python scripts/run.py ingest   — Load raw data into DuckDB
    python scripts/run.py dbt      — Run dbt deps + build
    python scripts/run.py train    — Train + predict + anomaly + cluster
    python scripts/run.py app      — Launch Streamlit app
    python scripts/run.py test     — Run pytest
    python scripts/run.py lint     — Run ruff check + format
    python scripts/run.py geojson  — Download taxi zone GeoJSON
"""

import argparse
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DBT_DIR = PROJECT_ROOT / "dbt_project"


def run(cmd: list[str], cwd=None, check=True):
    """Run a command and stream output."""
    print(f"\n>>> {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=cwd or PROJECT_ROOT, check=check)
    return result.returncode


def cmd_setup(_args):
    """Full setup: deps → ingest → dbt → train → geojson."""
    print("=== RideOps AI Setup ===\n")

    # 1. Sync dependencies
    run([sys.executable, "-m", "uv", "sync"])

    # 2. Check for raw data
    raw_dir = PROJECT_ROOT / "data" / "raw"
    parquet_files = list(raw_dir.glob("*.parquet")) if raw_dir.exists() else []
    if not parquet_files:
        print("\n[WARNING] No parquet files found in data/raw/")
        print("Download TLC data first: python -m ingestion.download_tlc_data")
        print("Then re-run: python scripts/run.py setup")
        return

    # 3. Ingest
    cmd_ingest(_args)

    # 4. dbt
    cmd_dbt(_args)

    # 5. Train
    cmd_train(_args)

    # 6. GeoJSON
    cmd_geojson(_args)

    print("\n=== Setup complete! Run 'python scripts/run.py app' to launch. ===")


def cmd_ingest(_args):
    """Load raw data into DuckDB."""
    run([sys.executable, "-m", "ingestion.load_raw"])


def cmd_dbt(_args):
    """Run dbt deps + build."""
    dbt_exe = PROJECT_ROOT / ".venv" / "Scripts" / "dbt.exe"
    if not dbt_exe.exists():
        dbt_exe = PROJECT_ROOT / ".venv" / "bin" / "dbt"
    dbt_cmd = str(dbt_exe) if dbt_exe.exists() else "dbt"

    run([dbt_cmd, "deps", "--profiles-dir", "."], cwd=DBT_DIR)
    run([dbt_cmd, "build", "--profiles-dir", "."], cwd=DBT_DIR)


def cmd_train(_args):
    """Train models, generate predictions, detect anomalies, cluster zones."""
    run([sys.executable, "-m", "forecasting.train"])
    run([sys.executable, "-m", "forecasting.predict"])
    run([sys.executable, "-m", "forecasting.anomaly"])
    run([sys.executable, "-m", "forecasting.clustering"])


def cmd_app(_args):
    """Launch Streamlit app."""
    run([sys.executable, "-m", "streamlit", "run", "app/streamlit_app.py"])


def cmd_test(_args):
    """Run pytest."""
    run([sys.executable, "-m", "pytest", "tests/", "-v"])


def cmd_lint(_args):
    """Run ruff check + format."""
    run([sys.executable, "-m", "ruff", "check", "."])
    run([sys.executable, "-m", "ruff", "format", "--check", "."])


def cmd_geojson(_args):
    """Download taxi zone GeoJSON."""
    run([sys.executable, "scripts/download_geojson.py"])


def main():
    parser = argparse.ArgumentParser(description="RideOps AI task runner")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    subparsers.add_parser("setup", help="Full setup")
    subparsers.add_parser("ingest", help="Load raw data")
    subparsers.add_parser("dbt", help="Run dbt build")
    subparsers.add_parser("train", help="Train models")
    subparsers.add_parser("app", help="Launch Streamlit")
    subparsers.add_parser("test", help="Run tests")
    subparsers.add_parser("lint", help="Run linter")
    subparsers.add_parser("geojson", help="Download GeoJSON")

    args = parser.parse_args()

    commands = {
        "setup": cmd_setup,
        "ingest": cmd_ingest,
        "dbt": cmd_dbt,
        "train": cmd_train,
        "app": cmd_app,
        "test": cmd_test,
        "lint": cmd_lint,
        "geojson": cmd_geojson,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
