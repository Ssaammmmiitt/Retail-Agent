"""Mask personal data: PII columns by name, emails and phone numbers in text by pattern."""

from __future__ import annotations

import json
import re
from typing import Any

NAME_MASK, EMAIL_MASK, PHONE_MASK = "[NAME]", "[EMAIL]", "[PHONE]"
MASK = "[REDACTED]"

# DIM_CUSTOMER columns marked PII in docs/schema.md, and the mask each one gets.
PII_COLUMNS = {"CUSTOMER_NM": NAME_MASK, "EMAIL_TXT": EMAIL_MASK, "PHONE_NUM": PHONE_MASK}

# Aliases Claude might give those columns, e.g. SELECT CUSTOMER_NM AS full_name.
_NAME_KEY = re.compile(r"^(?:customer_|full_|first_|last_)?name$", re.IGNORECASE)
_EMAIL_KEY = re.compile(r"e_?mail", re.IGNORECASE)
_PHONE_KEY = re.compile(r"phone|mobile|contact_n", re.IGNORECASE)
# Keys that stay readable even when the SQL touched a PII column.
_SAFE_KEY = re.compile(r"(?:_ID|_KY|_DT|_TYPE|_FLG)$", re.IGNORECASE)

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# A digit run that is not glued to a letter, digit or hyphen, so "t20660710-0043" never matches.
_NUMBER = re.compile(r"(?<![\w-])(\+?\(?\d[\d\s().-]{5,}\d)(?![\w-])")
# Only a number right after one of these words (or starting with +) counts as a phone,
# so "item code 98698089808" stays as it is.
_PHONE_CUE = re.compile(
    r"\b(?:call|phone|ph|mobile|mob|cell|tel|telephone|contact|reach|whatsapp|sms|text|dial)"
    r"\b(?:\s+(?:me|us|him|her|them|at|on|no|number|is|:))*[\s:.#-]*$",
    re.IGNORECASE,
)
_PII_IN_SQL = re.compile(r"\b(?:" + "|".join(PII_COLUMNS) + r")\b", re.IGNORECASE)


def touches_pii(sql: str) -> bool:
    return bool(_PII_IN_SQL.search(sql or ""))


def _mask_number(match: re.Match[str]) -> str:
    number = match.group(1)
    digits = sum(c.isdigit() for c in number)
    before = match.string[max(0, match.start() - 40) : match.start()]
    is_phone = 7 <= digits <= 15 and (number.startswith("+") or _PHONE_CUE.search(before))
    return PHONE_MASK if is_phone else number


def mask_text(text: str) -> str:
    """Mask emails anywhere, and numbers that read as phone numbers."""
    return _NUMBER.sub(_mask_number, _EMAIL.sub(EMAIL_MASK, text))


def column_mask(key: str) -> str | None:
    """The mask for a PII column or a recognisable alias of one, else None."""
    key = str(key)
    if key.upper() in PII_COLUMNS:
        return PII_COLUMNS[key.upper()]
    if _EMAIL_KEY.search(key):
        return EMAIL_MASK
    if _PHONE_KEY.search(key):
        return PHONE_MASK
    if _NAME_KEY.match(key):
        return NAME_MASK
    return None


def mask_rows(rows: list[dict], sql: str = "") -> list[dict]:
    """Return a masked copy of query rows.

    PII columns and their aliases are masked by name; other text is masked by pattern.
    When the SQL reads a PII column under an unknown alias, every string except
    id/type/date columns is masked too.
    """
    strict = touches_pii(sql)
    masked = []
    for row in rows:
        clean = {}
        for key, value in row.items():
            mask = column_mask(key)
            if value is None:
                clean[key] = None
            elif mask:
                clean[key] = mask
            elif strict and isinstance(value, str) and not _SAFE_KEY.search(str(key)):
                clean[key] = MASK
            elif isinstance(value, str):
                clean[key] = mask_text(value)
            else:
                clean[key] = value
        masked.append(clean)
    return masked


def mask_tool_text(text: str, tool: str, tool_input: dict) -> str:
    """Mask one tool's text output: a summary line, then JSON rows or one value per line."""
    summary, _, body = text.partition("\n")
    if tool == "sample_values":
        mask = column_mask(str(tool_input.get("column") or ""))
        values = [line for line in body.splitlines() if line.strip()]
        if mask and values:
            return f"{summary}\n" + "\n".join(mask for _ in values)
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
