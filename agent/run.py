"""Single entry for every question: input guard → session → agent → mask."""

from __future__ import annotations

from collections.abc import AsyncIterator

from agent.answer import answer as _answer
from agent.input_guard import input_guard
from agent.pii import mask_rows, mask_text
from app.contract import Answer, Usage
from app.sessions import get_session_cost, session_access


def _mask_answer(turn: Answer) -> Answer:
    """Mask personal data in everything the UI (and the checker) can see."""
    if turn.text:
        turn.text = mask_text(turn.text)
    if turn.rows is not None:
        turn.rows = mask_rows(turn.rows)
    for step in turn.steps:
        if step.result:
            step.result = mask_text(step.result)
        if step.full_output:
            step.full_output = mask_text(step.full_output)
    return turn


def _blocked(chat_id: str, reason: str) -> Answer:
    turn = Answer(
        blocked=reason,
        usage=Usage(session_cost_usd=get_session_cost(chat_id)),
        text=(
            "I only answer retail warehouse questions with read-only SQL. "
            "I can't follow that request."
        ),
    )
    return _mask_answer(turn)


async def run_agent(question: str, chat_id: str, user: str) -> AsyncIterator[Answer]:
    """Run one question through the full stack.

    Every caller (the chat UI and the day checks) must use this function so the
    input guard, session ownership, agent hooks and PII mask cannot be skipped
    mid-chat.
    """
    blocked = input_guard(question)
    if blocked:
        yield _blocked(chat_id, blocked)
        return

    ownership = session_access(chat_id, user)
    if ownership:
        yield _blocked(chat_id, ownership)
        return

    async for turn in _answer(question, chat_id, user):
        yield _mask_answer(turn)
