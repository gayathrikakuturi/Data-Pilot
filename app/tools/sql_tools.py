"""
SQL execution tools — run validated SQL queries against an in-memory SQLite copy of the dataset.
This prevents any risk of injection or DB modification.
"""
import sqlite3
import logging
import re
from typing import Dict, Any
import pandas as pd

logger = logging.getLogger(__name__)

# Allowed SQL statement prefixes (read-only)
ALLOWED_PREFIXES = ("select", "with")


def _validate_sql(query: str) -> bool:
    """Only allow read-only SELECT and CTE queries."""
    clean = query.strip().lower()
    if not any(clean.startswith(p) for p in ALLOWED_PREFIXES):
        return False
    # Block destructive keywords
    dangerous = ["drop", "delete", "insert", "update", "alter", "truncate", "create", "exec"]
    for kw in dangerous:
        if re.search(rf"\b{kw}\b", clean):
            return False
    return True


def execute_sql(df: pd.DataFrame, query: str, table_name: str = "data") -> Dict[str, Any]:
    """
    Load a DataFrame into an in-memory SQLite DB and execute a validated SQL query.
    Returns result as a list of dicts.
    """
    if not _validate_sql(query):
        return {
            "error": "Query rejected: only read-only SELECT queries are permitted.",
            "query": query,
        }
    try:
        conn = sqlite3.connect(":memory:")
        df.to_sql(table_name, conn, if_exists="replace", index=False)
        cursor = conn.execute(query)
        columns = [desc[0] for desc in cursor.description]
        rows = cursor.fetchall()
        conn.close()

        result = [dict(zip(columns, row)) for row in rows]
        return {
            "type": "sql_result",
            "query": query,
            "columns": columns,
            "result": result,
            "row_count": len(result),
        }
    except Exception as e:
        logger.error(f"SQL execution error: {e} | query: {query}")
        return {"error": str(e), "query": query}


def get_table_schema(df: pd.DataFrame) -> str:
    """Return a CREATE TABLE–style schema string for LLM context."""
    lines = ["CREATE TABLE data ("]
    for col, dtype in df.dtypes.items():
        if "int" in str(dtype):
            sql_type = "INTEGER"
        elif "float" in str(dtype):
            sql_type = "REAL"
        elif "datetime" in str(dtype):
            sql_type = "TEXT"  # SQLite has no native datetime
        else:
            sql_type = "TEXT"
        lines.append(f"    {col} {sql_type},")
    lines[-1] = lines[-1].rstrip(",")
    lines.append(");")
    return "\n".join(lines)
