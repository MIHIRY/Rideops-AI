"""Shared DuckDB connection for Streamlit app."""

from pathlib import Path

import duckdb
import streamlit as st

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "rideops.duckdb"


@st.cache_resource
def get_connection():
    """Get a read-only DuckDB connection, cached across Streamlit reruns."""
    return duckdb.connect(str(DB_PATH), read_only=True)


def query(sql: str, params=None):
    """Execute a SQL query and return a pandas DataFrame."""
    con = get_connection()
    if params:
        return con.execute(sql, params).df()
    return con.execute(sql).df()
