"""Run read-only SQL against Snowflake and return JSON-serializable rows."""

from __future__ import annotations

import os
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import snowflake.connector
from snowflake.connector.errors import Error as SnowflakeError

from agent.guard import GuardError, guard

ROW_LIMIT = 100
QUERY_TIMEOUT_SECONDS = 15


def _connect():
    """Open a Snowflake connection from SNOWFLAKE_* environment variables."""
    required = (
        "SNOWFLAKE_ACCOUNT",
        "SNOWFLAKE_USER",
        "SNOWFLAKE_PASSWORD",
        "SNOWFLAKE_WAREHOUSE",
        "SNOWFLAKE_DATABASE",
        "SNOWFLAKE_SCHEMA",
        "SNOWFLAKE_ROLE",
    )
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"Missing Snowflake env vars: {', '.join(missing)}")

    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
        role=os.environ["SNOWFLAKE_ROLE"],
        login_timeout=QUERY_TIMEOUT_SECONDS,
        network_timeout=QUERY_TIMEOUT_SECONDS,
        session_parameters={
            "STATEMENT_TIMEOUT_IN_SECONDS": QUERY_TIMEOUT_SECONDS,
        },
    )


def _cell(value: Any) -> Any:
    """Make one cell JSON-serializable for the UI and Pass 2."""
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def run(sql: str) -> list[dict[str, Any]]:
    """Guard, then execute SQL on Snowflake; return up to ROW_LIMIT rows as dicts.

    Raises:
        GuardError: when the SQL is not a single read-only SELECT / WITH.
        snowflake.connector.errors.Error: on Snowflake query/connection failures.
        RuntimeError: if required env vars are missing.
    """
    guard(sql)

    conn = None
    cursor = None
    try:
        conn = _connect()
        cursor = conn.cursor()
        cursor.execute(sql)
        columns = [col[0] for col in (cursor.description or [])]
        raw_rows = cursor.fetchmany(ROW_LIMIT)
        return [
            {columns[i]: _cell(value) for i, value in enumerate(row)}
            for row in raw_rows
        ]
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


__all__ = ["GuardError", "QUERY_TIMEOUT_SECONDS", "ROW_LIMIT", "SnowflakeError", "run"]
