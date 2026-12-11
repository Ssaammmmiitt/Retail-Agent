"""Structured reply shape Claude must return for warehouse questions."""

from pydantic import BaseModel


class SqlReply(BaseModel):
    """Claude's output_format: SQL + explanation, or a plain reply."""

    sql: str | None = None
    explanation: str | None = None
    reply: str | None = None
