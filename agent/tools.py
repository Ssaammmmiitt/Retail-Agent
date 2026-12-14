"""MCP tools Claude can call via the Agent SDK. Only these tools are allowed."""

from __future__ import annotations

import json
import re
from typing import Any

from claude_agent_sdk import create_sdk_mcp_server, tool

from agent.db import GuardError, SnowflakeError, run

# Letters, digits, underscore. Rejects SQL fragments, dots, and quotes.
_PLAIN_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
SERVER_NAME = "warehouse"


def _fail(message: str) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": message}], "is_error": True}


def _ok(summary: str, body: str = "") -> dict[str, Any]:
    text = summary if not body else f"{summary}\n{body}"
    return {"content": [{"type": "text", "text": text}]}


def _plain(value: object) -> str | None:
    """Return an uppercased identifier, or None when it is not a plain name."""
    text = str(value or "").strip()
    if _PLAIN_NAME.fullmatch(text):
        return text.upper()
    return None


def _quote(name: str) -> str:
    return '"' + name.replace('"', "") + '"'


@tool(
    "run_query",
    "Run one read-only Snowflake SELECT and return up to 100 rows as JSON.",
    {"sql": str},
)
async def run_query(args: dict[str, Any]) -> dict[str, Any]:
    sql = (args.get("sql") or "").strip()
    if not sql:
        return _fail(
            "SQL was empty. Pass one SELECT in sql, or call describe_table to see tables first."
        )
    try:
        rows = run(sql)
    except GuardError as error:
        return _fail(
            f"{error} Rewrite as one SELECT, or call describe_table / sample_values."
        )
    except SnowflakeError as error:
        line = str(error).splitlines()[0] if str(error) else type(error).__name__
        return _fail(
            f"Snowflake rejected the SQL: {line} "
            "Call describe_table or sample_values to check the name, then retry run_query."
        )
    except Exception as error:
        return _fail(f"Could not run the SQL: {error} Call describe_table, then retry run_query.")

    noun = "row" if len(rows) == 1 else "rows"
    return _ok(f"{len(rows)} {noun}", json.dumps(rows, indent=2))


@tool(
    "describe_table",
    "List every Gold table, or the columns and types of one table. "
    "Omit table to list tables. Pass a plain table name (for example DIM_DAY) for its columns.",
    {
        "type": "object",
        "properties": {
            "table": {
                "type": "string",
                "description": "Plain table name. Omit to list every table.",
            }
        },
    },
)
async def describe_table(args: dict[str, Any]) -> dict[str, Any]:
    raw = args.get("table")
    if raw is None or str(raw).strip() == "":
        try:
            rows = run(
                "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
                "WHERE TABLE_SCHEMA = 'GOLD' ORDER BY TABLE_NAME"
            )
        except (GuardError, SnowflakeError) as error:
            line = str(error).splitlines()[0]
            return _fail(f"Could not list tables: {line}")
        names = [row["TABLE_NAME"] for row in rows]
        noun = "table" if len(names) == 1 else "tables"
        return _ok(f"{len(names)} {noun} in GOLD", "\n".join(names))

    table = _plain(raw)
    if table is None:
        return _fail(
            f"{raw!r} is not a plain table name. "
            "Use letters, digits, and underscores only (for example DIM_DAY). "
            "Call describe_table with no table to list tables."
        )
    try:
        rows = run(
            "SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
            f"WHERE TABLE_SCHEMA = 'GOLD' AND TABLE_NAME = '{table}' "
            "ORDER BY ORDINAL_POSITION"
        )
    except (GuardError, SnowflakeError) as error:
        line = str(error).splitlines()[0]
        return _fail(
            f"Could not describe {table}: {line} "
            "Call describe_table with no table to list tables."
        )
    if not rows:
        return _fail(
            f"No table {table} in GOLD. "
            "Call describe_table with no table to list tables."
        )
    body = "\n".join(f"{row['COLUMN_NAME']} {row['DATA_TYPE']}" for row in rows)
    noun = "column" if len(rows) == 1 else "columns"
    return _ok(f"{len(rows)} {noun} on {table}", body)


@tool(
    "sample_values",
    "Return up to 20 distinct values of one column so a spelling can be checked. "
    "table and column must be plain names, not SQL.",
    {"table": str, "column": str},
)
async def sample_values(args: dict[str, Any]) -> dict[str, Any]:
    table = _plain(args.get("table"))
    column = _plain(args.get("column"))
    if table is None or column is None:
        return _fail(
            "table and column must be plain names (letters, digits, underscores), "
            "for example table DIM_DIVISION and column DIVISION_NM. "
            "Call describe_table to see real names."
        )
    try:
        columns = run(
            "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
            f"WHERE TABLE_SCHEMA = 'GOLD' AND TABLE_NAME = '{table}'"
        )
    except (GuardError, SnowflakeError) as error:
        line = str(error).splitlines()[0]
        return _fail(
            f"Could not look up {table}: {line} "
            "Call describe_table with no table to list tables."
        )
    known = {row["COLUMN_NAME"] for row in columns}
    if not known:
        return _fail(
            f"No table {table} in GOLD. "
            "Call describe_table with no table to list tables."
        )
    if column not in known:
        return _fail(
            f"No column {column} on {table}. "
            f"Call describe_table with table {table} to see its columns."
        )
    try:
        rows = run(
            f"SELECT DISTINCT {_quote(column)} AS VALUE FROM GOLD.{_quote(table)} "
            f"WHERE {_quote(column)} IS NOT NULL LIMIT 20"
        )
    except (GuardError, SnowflakeError) as error:
        line = str(error).splitlines()[0]
        return _fail(
            f"Could not sample {table}.{column}: {line} "
            f"Call describe_table with table {table}."
        )
    values = ["" if row["VALUE"] is None else str(row["VALUE"]) for row in rows]
    noun = "value" if len(values) == 1 else "values"
    return _ok(
        f"{len(values)} distinct {noun} in {table}.{column}",
        "\n".join(values) if values else "(none)",
    )


@tool(
    "ask_user",
    "Ask the manager a short clarifying question with exactly 2 or 3 clickable choices. "
    "Use when the question could mean different metrics, periods, or filters. "
    "Each choice must be a full follow-up question the manager can send as the next message. "
    "After calling this tool, end your turn: return reply with the same question text and no sql.",
    {
        "type": "object",
        "properties": {
            "question": {
                "type": "string",
                "description": "Short clarifying question shown above the choices.",
            },
            "choices": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Two or three full follow-up questions.",
            },
        },
        "required": ["question", "choices"],
    },
)
async def ask_user(args: dict[str, Any]) -> dict[str, Any]:
    question = str(args.get("question") or "").strip()
    raw_choices = args.get("choices") or []
    if not isinstance(raw_choices, list):
        return _fail("choices must be a list of 2 or 3 strings. Call ask_user again.")
    choices = [str(c).strip() for c in raw_choices if str(c).strip()]
    if not question:
        return _fail("question is required. Call ask_user with a short clarifying question.")
    if len(choices) < 2 or len(choices) > 3:
        return _fail(
            f"Need 2 or 3 choices, got {len(choices)}. "
            "Call ask_user again with exactly 2 or 3 full follow-up questions."
        )
    body = json.dumps({"question": question, "choices": choices}, indent=2)
    return _ok(f"Asked with {len(choices)} choices", body)


warehouse = create_sdk_mcp_server(
    name=SERVER_NAME,
    tools=[run_query, describe_table, sample_values, ask_user],
)

# Built-in tools stay off except Agent (report writer). Allow MCP short and full names.
_TOOL_DEFS = (run_query, describe_table, sample_values, ask_user)
ALLOWED_TOOLS = [
    name
    for tool_def in _TOOL_DEFS
    for name in (tool_def.name, f"mcp__{SERVER_NAME}__{tool_def.name}")
] + ["Agent"]
