"""Build a Chart for the UI from query rows, or validate one Claude suggested."""

from __future__ import annotations

import re

from app.contract import Chart

_TIME = re.compile(
    r"month|week|date|day|year|period|quarter|calendar|sale_dt|calendar_dt",
    re.IGNORECASE,
)


def _numeric(rows: list[dict], col: str) -> bool:
    return all(
        (v := row.get(col)) is None or isinstance(v, (int, float)) and not isinstance(v, bool)
        for row in rows
    )


def chart_from_rows(rows: list[dict] | None) -> Chart | None:
    """Pick a bar or line chart when the rows have a category/period and a metric."""
    if not rows or len(rows) < 2:
        return None
    cols = list(rows[0].keys())
    if len(cols) < 2:
        return None

    numeric = [c for c in cols if _numeric(rows, c)]
    categorical = [c for c in cols if c not in numeric]
    if not numeric:
        return None

    x: str | None = None
    chart_type: str = "bar"
    for col in categorical:
        if _TIME.search(col):
            x, chart_type = col, "line"
            break
    if x is None and categorical:
        x = categorical[0]
    if x is None:
        for col in numeric:
            if _TIME.search(col):
                x, chart_type = col, "line"
                break
    if x is None:
        return None

    y = [c for c in numeric if c != x]
    if not y:
        return None
    return Chart(type=chart_type, x=x, y=y[:1], partial_last=False)  # type: ignore[arg-type]


def resolve_chart(suggested: Chart | None, rows: list[dict] | None) -> Chart | None:
    """Use Claude's chart when its columns exist in the rows; otherwise infer."""
    if not rows:
        return None
    if suggested is not None:
        keys = set(rows[0].keys())
        y = [c for c in suggested.y if c in keys and c != suggested.x]
        if suggested.x in keys and y and len(rows) >= 2:
            return Chart(
                type=suggested.type,
                x=suggested.x,
                y=y[:1],
                partial_last=suggested.partial_last,
            )
    return chart_from_rows(rows)
