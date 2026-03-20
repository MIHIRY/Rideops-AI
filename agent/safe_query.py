"""Multi-layer SQL safety for the AI agent.

Validates and executes SQL queries against DuckDB with six layers of defense:
1. Blocked keywords (DDL/DML)
2. Blocked functions (filesystem access)
3. Blocked patterns (file paths, multi-statement, comments)
4. Table whitelist validation
5. Auto-LIMIT enforcement
6. Read-only DuckDB connection
"""

import re

import duckdb

from agent.config import ALLOWED_TABLES, DB_PATH, MAX_QUERY_ROWS

# Layer 1: Blocked SQL keywords (case-insensitive, word-boundary matched)
BLOCKED_KEYWORDS = [
    "DROP",
    "CREATE",
    "ALTER",
    "INSERT",
    "UPDATE",
    "DELETE",
    "TRUNCATE",
    "REPLACE",
    "MERGE",
    "UPSERT",
    "ATTACH",
    "DETACH",
    "INSTALL",
    "LOAD",
    "COPY",
    "CALL",
    "EXECUTE",
    "PRAGMA",
    "GRANT",
    "REVOKE",
    "BEGIN",
    "COMMIT",
    "ROLLBACK",
    "SET",
]

# Layer 2: Blocked DuckDB functions (filesystem/extension access)
BLOCKED_FUNCTIONS = [
    "read_parquet",
    "read_csv",
    "read_csv_auto",
    "read_json",
    "read_json_auto",
    "read_text",
    "read_blob",
    "glob",
    "range",
    "query",
    "query_table",
    "write_parquet",
    "write_csv",
    "http_get",
    "http_post",
]

# Layer 3: Blocked patterns
BLOCKED_PATTERNS = [
    r";\s*\S",  # Multi-statement (semicolon followed by more SQL)
    r"--",  # Single-line comments
    r"/\*",  # Block comments
    r"[A-Za-z]:\\",  # Windows file paths
    r"/home/",  # Unix file paths
    r"\.\./",  # Relative paths
    r"\./",  # Current directory
]


class QueryValidationError(Exception):
    """Raised when a query fails safety validation."""


def validate_query(sql: str) -> str:
    """Validate SQL query against all safety layers.

    Returns the (possibly modified) query if valid.
    Raises QueryValidationError if blocked.
    """
    sql_stripped = sql.strip().rstrip(";")
    sql_upper = sql_stripped.upper()

    # Layer 1: Blocked keywords
    for keyword in BLOCKED_KEYWORDS:
        pattern = rf"\b{keyword}\b"
        if re.search(pattern, sql_upper):
            raise QueryValidationError(
                f"Blocked: '{keyword}' statements are not allowed. "
                f"Only SELECT queries are permitted."
            )

    # Layer 2: Blocked functions
    sql_lower = sql_stripped.lower()
    for func in BLOCKED_FUNCTIONS:
        if func in sql_lower:
            raise QueryValidationError(
                f"Blocked: '{func}' function is not allowed. "
                f"Only queries against existing tables are permitted."
            )

    # Layer 3: Blocked patterns
    for pattern in BLOCKED_PATTERNS:
        if re.search(pattern, sql_stripped):
            raise QueryValidationError(
                "Blocked: query contains a disallowed pattern. "
                "Only simple SELECT queries are permitted."
            )

    # Must start with SELECT or WITH
    first_word = sql_upper.split()[0] if sql_upper.split() else ""
    if first_word not in ("SELECT", "WITH"):
        raise QueryValidationError(
            f"Blocked: query must start with SELECT or WITH. Got: '{first_word}'"
        )

    # Layer 4: Table whitelist
    _validate_tables(sql_stripped)

    # Layer 5: Auto-LIMIT
    if "LIMIT" not in sql_upper:
        sql_stripped = f"{sql_stripped}\nLIMIT {MAX_QUERY_ROWS}"

    return sql_stripped


def _validate_tables(sql: str) -> None:
    """Extract and validate table references against the whitelist."""
    # Extract CTE names (WITH name AS ...) so they aren't rejected
    cte_pattern = r"\bWITH\b\s+(\w+)\s+AS\b"
    cte_continuation = r",\s*(\w+)\s+AS\b"
    cte_names = {m.lower() for m in re.findall(cte_pattern, sql, re.IGNORECASE)}
    cte_names.update(m.lower() for m in re.findall(cte_continuation, sql, re.IGNORECASE))

    # Match table names after FROM and JOIN (handles aliases)
    table_pattern = r"(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)"
    matches = re.findall(table_pattern, sql, re.IGNORECASE)

    allowed_set = {t.lower() for t in ALLOWED_TABLES}
    # CTE names and subquery aliases are also allowed
    allowed_set.update(cte_names)

    for table_name in matches:
        if table_name.lower() not in allowed_set:
            raise QueryValidationError(
                f"Blocked: table '{table_name}' is not in the allowed list. "
                f"Allowed tables: {', '.join(sorted(ALLOWED_TABLES))}"
            )


def execute_safe_query(sql: str, db_path=None) -> dict:
    """Validate and execute a SQL query safely.

    Returns dict with:
        - success: bool
        - columns: list of column names (if success)
        - rows: list of row tuples (if success)
        - row_count: number of rows returned (if success)
        - error: error message (if not success)
    """
    db_path = str(db_path or DB_PATH)

    # Validate
    try:
        validated_sql = validate_query(sql)
    except QueryValidationError as e:
        return {"success": False, "error": str(e)}

    # Execute with read-only connection (Layer 6)
    try:
        con = duckdb.connect(db_path, read_only=True)
        result = con.execute(validated_sql)
        columns = [desc[0] for desc in result.description]
        rows = result.fetchall()
        con.close()

        return {
            "success": True,
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
        }
    except Exception as e:
        return {"success": False, "error": f"Query execution error: {e}"}
