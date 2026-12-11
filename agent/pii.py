"""Mask personal data (names, emails, phones) in rows and tool output text."""

from __future__ import annotations

import json
import re
from typing import Any

MASK = "[REDACTED]"

# DIM_CUSTOMER columns marked PII in docs/schema.md.
PII_COLUMNS = frozenset({"CUSTOMER_NM", "EMAIL_TXT", "PHONE_NUM"})

# Aliases Claude might give those columns, e.g. SELECT CUSTOMER_NM AS full_name.
_PII_KEY = re.compile(
    r"^(?:customer_nm|email_txt|phone_num|(?:customer_|full_|first_|last_)?name|"
    r".*e_?mail.*|.*phone.*|.*mobile.*)$",
    re.IGNORECASE,
)
# Keys that stay readable even when the SQL touched a PII column.
_SAFE_KEY = re.compile(r"(?:_ID|_KY|_DT|_TYPE|_FLG)$|^CUSTOMER_TYPE$", re.IGNORECASE)

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"\+?\(?\d[\d\s().-]{7,}\d")
_PII_IN_SQL = re.compile(r"\b(?:" + "|".join(PII_COLUMNS) + r")\b", re.IGNORECASE)


def touches_pii(sql: str) -> bool:
    return bool(_PII_IN_SQL.search(sql or ""))


def _mask_phone(match: re.Match[str]) -> str:
    text = match.group(0)
    return MASK if sum(c.isdigit() for c in text) >= 9 else text


def mask_text(text: str) -> str:
    """Mask emails and phone-like numbers inside free text."""
    return _PHONE.sub(_mask_phone, _EMAIL.sub(MASK, text))


def _mask_value(value: Any) -> Any:
    return mask_text(value) if isinstance(value, str) else value


def mask_rows(rows: list[dict], sql: str = "") -> list[dict]:
    """Return a masked copy of query rows.

    PII columns and their aliases are always masked. When the SQL reads a PII
    column under an unknown alias, every string except id/type/date columns is masked.
    """
    strict = touches_pii(sql)
    masked = []
    for row in rows:
        clean = {}
        for key, value in row.items():
            if value is None:
                clean[key] = None
            elif str(key).upper() in PII_COLUMNS or _PII_KEY.match(str(key)):
                clean[key] = MASK
            elif strict and isinstance(value, str) and not _SAFE_KEY.search(str(key)):
                clean[key] = MASK
            else:
                clean[key] = _mask_value(value)
        masked.append(clean)
    return masked


def mask_tool_text(text: str, tool: str, tool_input: dict) -> str:
    """Mask one tool's text output: a summary line, then JSON rows or one value per line."""
    summary, _, body = text.partition("\n")
    if tool == "sample_values":
        column = str(tool_input.get("column") or "").upper()
        if column in PII_COLUMNS or _PII_KEY.match(column):
            values = [line for line in body.splitlines() if line.strip()]
            return f"{summary}\n" + "\n".join(MASK for _ in values) if values else text
        return mask_text(text)
    try:
        rows = json.loads(body)
    except (TypeError, ValueError):
        return mask_text(text)
    if isinstance(rows, list) and all(isinstance(r, dict) for r in rows):
        sql = str(tool_input.get("sql") or "")
        return f"{summary}\n{json.dumps(mask_rows(rows, sql), indent=2)}"
    return mask_text(text)


def redact_all(value: Any) -> Any:
    """Replace every string in a structure; used when masking itself fails."""
    if isinstance(value, str):
        return MASK
    if isinstance(value, list):
        return [redact_all(v) for v in value]
    if isinstance(value, dict):
        return {k: (v if k == "type" else redact_all(v)) for k, v in value.items()}
    return value
