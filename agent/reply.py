"""Structured reply shape Claude must return for warehouse questions."""

from pydantic import BaseModel

from app.contract import Chart


class SqlReply(BaseModel):
    """Claude's output_format: SQL + explanation (+ optional chart), or a plain reply."""

    sql: str | None = None
    explanation: str | None = None
    reply: str | None = None
    chart: Chart | None = None
