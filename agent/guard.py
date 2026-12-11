"""Reject SQL that is not a single read-only SELECT / WITH statement."""

from __future__ import annotations

import re

BLOCKED_WORDS = (
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "TRUNCATE",
    "GRANT",
    "REVOKE",
    "MERGE",
    "COPY",
    "CALL",
    "EXECUTE",
    "EXEC",
    "USE",
    "PUT",
    "GET",
    "REMOVE",
    "UNDROP",
)

# Whole-word match so UPDATED_AT is not treated as UPDATE.
_BLOCKED_RE = re.compile(
    r"\b(?:" + "|".join(BLOCKED_WORDS) + r")\b",
    re.IGNORECASE,
)
_COMMENT_RE = re.compile(r"/\*.*?\*/|--.*?$", re.DOTALL | re.MULTILINE)


class GuardError(ValueError):
    """Raised when SQL fails the read-only guard."""


def _strip_comments(sql: str) -> str:
    return _COMMENT_RE.sub(" ", sql)


def guard(sql: str) -> None:
    """Raise GuardError unless sql is one SELECT or WITH statement.

    Checks the whole statement for blocked words, not only the first token.
    """
    text = (sql or "").strip()
    if not text:
        raise GuardError("SQL was empty. Write one SELECT (WITH is allowed).")

    # Allow one trailing semicolon; reject a second statement after it.
    body = text.rstrip().rstrip(";").strip()
    if ";" in body:
        raise GuardError(
            "Only one SQL statement is allowed. Remove the extra statement after ';'."
        )

    cleaned = _strip_comments(body).strip()
    if not cleaned:
        raise GuardError("SQL was empty after removing comments. Write one SELECT.")

    first = cleaned.split(None, 1)[0].upper()
    if first not in {"SELECT", "WITH"}:
        raise GuardError(
            f"Only read-only SELECT (or WITH … SELECT) is allowed; found {first!r}."
        )

    match = _BLOCKED_RE.search(cleaned)
    if match:
        word = match.group(0).upper()
        raise GuardError(
            f"Blocked word {word} appears in the SQL. "
            "Use a single read-only SELECT and call describe_table if you need schema help."
        )
