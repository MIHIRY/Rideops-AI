# RideOps AI — Windows Setup Script
# Usage: powershell -ExecutionPolicy Bypass -File setup.ps1

$ErrorActionPreference = "Stop"

Write-Host "=== RideOps AI Setup ===" -ForegroundColor Cyan
Write-Host ""

# 1. Check uv
Write-Host "[1/6] Checking uv..." -ForegroundColor Yellow
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "  uv not found. Installing via pip..." -ForegroundColor Red
    pip install uv
}
Write-Host "  uv OK" -ForegroundColor Green

# 2. Sync dependencies
Write-Host "[2/6] Syncing dependencies..." -ForegroundColor Yellow
uv sync --extra dev
Write-Host "  Dependencies synced" -ForegroundColor Green

# 3. Check for raw data
Write-Host "[3/6] Checking raw data..." -ForegroundColor Yellow
$rawDir = Join-Path $PSScriptRoot "data\raw"
$parquetFiles = @()
if (Test-Path $rawDir) {
    $parquetFiles = Get-ChildItem -Path $rawDir -Filter "*.parquet" -ErrorAction SilentlyContinue
}

if ($parquetFiles.Count -eq 0) {
    Write-Host "  No parquet files found in data/raw/" -ForegroundColor Red
    Write-Host "  Download TLC data first:" -ForegroundColor Red
    Write-Host "    .venv\Scripts\python -m ingestion.download_tlc_data" -ForegroundColor White
    Write-Host "  Then re-run: powershell -File setup.ps1" -ForegroundColor White
    exit 1
}
Write-Host "  Found $($parquetFiles.Count) parquet files" -ForegroundColor Green

# 4. Ingest into DuckDB
Write-Host "[4/6] Ingesting raw data into DuckDB..." -ForegroundColor Yellow
& .venv\Scripts\python -m ingestion.load_raw
Write-Host "  Ingestion complete" -ForegroundColor Green

# 5. dbt build
Write-Host "[5/6] Running dbt deps + build..." -ForegroundColor Yellow
$dbtExe = Join-Path $PSScriptRoot ".venv\Scripts\dbt.exe"
if (-not (Test-Path $dbtExe)) {
    $dbtExe = "dbt"
}
$dbtDir = Join-Path $PSScriptRoot "dbt_project"
& $dbtExe deps --profiles-dir . --project-dir $dbtDir
& $dbtExe build --profiles-dir . --project-dir $dbtDir
Write-Host "  dbt build complete" -ForegroundColor Green

# 6. Train models + download GeoJSON
Write-Host "[6/6] Training models & downloading GeoJSON..." -ForegroundColor Yellow
& .venv\Scripts\python -m forecasting.train
& .venv\Scripts\python -m forecasting.predict
& .venv\Scripts\python -m forecasting.anomaly
& .venv\Scripts\python -m forecasting.clustering
& .venv\Scripts\python scripts\download_geojson.py
Write-Host "  Training & GeoJSON complete" -ForegroundColor Green

Write-Host ""
Write-Host "=== Setup complete! ===" -ForegroundColor Cyan
Write-Host "Launch the app: .venv\Scripts\python -m streamlit run app\streamlit_app.py" -ForegroundColor White
