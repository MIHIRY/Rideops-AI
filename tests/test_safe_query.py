"""Tests for agent SQL safety validation."""

import pytest

from agent.safe_query import QueryValidationError, validate_query


class TestBlockedKeywords:
    """Layer 1: DDL/DML keywords are blocked."""

    @pytest.mark.parametrize(
        "keyword",
        [
            "DROP TABLE foo",
            "CREATE TABLE foo (id INT)",
            "ALTER TABLE foo ADD col INT",
            "INSERT INTO foo VALUES (1)",
            "UPDATE foo SET x = 1",
            "DELETE FROM foo",
            "TRUNCATE TABLE foo",
            "COPY foo TO '/tmp/out.csv'",
            "ATTACH DATABASE ':memory:'",
            "INSTALL httpfs",
            "LOAD httpfs",
            "PRAGMA database_list",
            "SET memory_limit = '4GB'",
        ],
    )
    def test_blocked_keywords(self, keyword):
        with pytest.raises(QueryValidationError, match="Blocked"):
            validate_query(keyword)


class TestBlockedFunctions:
    """Layer 2: Filesystem/extension functions are blocked."""

    @pytest.mark.parametrize(
        "func",
        [
            "SELECT * FROM read_parquet('data.parquet')",
            "SELECT * FROM read_csv('data.csv')",
            "SELECT * FROM read_csv_auto('data.csv')",
            "SELECT * FROM read_json('data.json')",
            "SELECT * FROM glob('/tmp/*')",
            "SELECT * FROM range(1, 100)",
        ],
    )
    def test_blocked_functions(self, func):
        with pytest.raises(QueryValidationError, match="Blocked"):
            validate_query(func)


class TestBlockedPatterns:
    """Layer 3: Dangerous patterns are blocked."""

    def test_multi_statement(self):
        with pytest.raises(QueryValidationError, match="Blocked"):
            validate_query("SELECT 1; DROP TABLE foo")

    def test_sql_comments_single(self):
        with pytest.raises(QueryValidationError, match="Blocked"):
            validate_query("SELECT 1 -- drop table")

    def test_sql_comments_block(self):
        with pytest.raises(QueryValidationError, match="Blocked"):
            validate_query("SELECT /* hidden */ 1")

    def test_windows_path(self):
        with pytest.raises(QueryValidationError, match="Blocked"):
            validate_query("SELECT * FROM 'C:\\Users\\data.csv'")

    def test_unix_path(self):
        with pytest.raises(QueryValidationError, match="Blocked"):
            validate_query("SELECT * FROM '/home/user/data.csv'")

    def test_relative_path(self):
        with pytest.raises(QueryValidationError, match="Blocked"):
            validate_query("SELECT * FROM '../secret.db'")

    def test_must_start_with_select_or_with(self):
        with pytest.raises(QueryValidationError, match="must start with SELECT or WITH"):
            validate_query("EXPLAIN SELECT 1")


class TestTableWhitelist:
    """Layer 4: Only whitelisted tables are allowed."""

    def test_allowed_table(self):
        result = validate_query("SELECT * FROM dim_zone LIMIT 10")
        assert "dim_zone" in result

    def test_blocked_table(self):
        with pytest.raises(QueryValidationError, match="not in the allowed list"):
            validate_query("SELECT * FROM raw_trips_2024")

    def test_cte_names_allowed(self):
        sql = """
        WITH top AS (
            SELECT zone_id, COUNT(*) as cnt
            FROM hourly_zone_demand
            GROUP BY zone_id
            ORDER BY cnt DESC
            LIMIT 5
        )
        SELECT * FROM top
        """
        result = validate_query(sql)
        assert "top" in result.lower()

    def test_multiple_ctes_allowed(self):
        sql = """
        WITH zone_stats AS (
            SELECT zone_id, AVG(trip_count) as avg_trips
            FROM hourly_zone_demand
            GROUP BY zone_id
        ),
        ranked AS (
            SELECT *, ROW_NUMBER() OVER (ORDER BY avg_trips DESC) as rk
            FROM zone_stats
        )
        SELECT * FROM ranked WHERE rk <= 10
        """
        result = validate_query(sql)
        assert "ranked" in result.lower()

    def test_join_whitelisted_tables(self):
        sql = """
        SELECT dz.zone_name, h.trip_count
        FROM hourly_zone_demand h
        JOIN dim_zone dz ON dz.location_id = h.zone_id
        LIMIT 10
        """
        result = validate_query(sql)
        assert "dim_zone" in result


class TestAutoLimit:
    """Layer 5: Auto-LIMIT enforcement."""

    def test_adds_limit_when_missing(self):
        result = validate_query("SELECT * FROM dim_zone")
        assert "LIMIT" in result

    def test_preserves_existing_limit(self):
        result = validate_query("SELECT * FROM dim_zone LIMIT 10")
        assert result.count("LIMIT") == 1

    def test_limit_value(self):
        result = validate_query("SELECT * FROM dim_zone")
        assert "LIMIT 500" in result


class TestValidQueries:
    """Ensure legitimate queries pass all layers."""

    def test_simple_select(self):
        result = validate_query("SELECT * FROM dim_zone LIMIT 10")
        assert "SELECT" in result

    def test_aggregation(self):
        result = validate_query("SELECT borough, COUNT(*) FROM dim_zone GROUP BY borough")
        assert "dim_zone" in result

    def test_with_clause(self):
        sql = "WITH x AS (SELECT 1 as n FROM dim_zone) SELECT * FROM x"
        result = validate_query(sql)
        assert "x" in result.lower()
