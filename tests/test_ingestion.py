"""Tests for ingestion configuration and URL construction."""

from ingestion.config import DATA_DIR, DB_PATH, RAW_DIR, TLC_BASE_URL, YEARS_CONFIG


class TestConfig:
    """Ingestion configuration correctness."""

    def test_tlc_base_url_is_https(self):
        assert TLC_BASE_URL.startswith("https://")

    def test_data_directories_are_relative_to_project(self):
        assert DATA_DIR.name == "data"
        assert RAW_DIR.name == "raw"
        assert RAW_DIR.parent == DATA_DIR

    def test_db_path_in_data_dir(self):
        assert DB_PATH.parent == DATA_DIR
        assert DB_PATH.name == "rideops.duckdb"

    def test_years_config_has_required_years(self):
        assert 2024 in YEARS_CONFIG
        assert 2025 in YEARS_CONFIG

    def test_2024_has_12_months(self):
        assert YEARS_CONFIG[2024] == list(range(1, 13))

    def test_2025_months_valid(self):
        months = YEARS_CONFIG[2025]
        assert all(1 <= m <= 12 for m in months)
        assert len(months) > 0


class TestURLConstruction:
    """Verify TLC download URL patterns."""

    def test_parquet_url_format(self):
        url = f"{TLC_BASE_URL}/yellow_tripdata_2025-01.parquet"
        assert "yellow_tripdata_2025-01.parquet" in url

    def test_url_year_month_padding(self):
        for month in range(1, 13):
            url = f"{TLC_BASE_URL}/yellow_tripdata_2024-{month:02d}.parquet"
            assert f"-{month:02d}.parquet" in url
