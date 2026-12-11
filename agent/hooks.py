"""Agent SDK hooks.

PreToolUse runs the SQL guard before every run_query.
PostToolUse masks personal data in run_query / sample_values output before Claude reads it.
"""

from __future__ import annotations

from typing import Any

from claude_agent_sdk import HookMatcher

from agent.guard import GuardError, guard
from agent.pii import mask_tool_text, redact_all


def _short_name(tool_name: str) -> str:
    return tool_name.rsplit("__", 1)[-1]


async def guard_run_query(
    input_data: dict[str, Any],
    tool_use_id: str | None,
    context: Any,
) -> dict[str, Any]:
    """Deny run_query when the SQL fails the read-only guard."""
    if _short_name(str(input_data.get("tool_name") or "")) != "run_query":
        return {}

    tool_input = input_data.get("tool_input") or {}
    sql = tool_input.get("sql") if isinstance(tool_input, dict) else None
    try:
        guard(str(sql or ""))
    except GuardError as error:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": str(error),
            }
        }
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
        }
    }


def _mask_response(response: Any, tool: str, tool_input: dict) -> Any:
    """Mask every text part of an MCP tool response, keeping its shape."""
    if isinstance(response, str):
        return mask_tool_text(response, tool, tool_input)
    if isinstance(response, list):
        return [_mask_response(part, tool, tool_input) for part in response]
    if isinstance(response, dict):
        if isinstance(response.get("text"), str):
            return {**response, "text": mask_tool_text(response["text"], tool, tool_input)}
        if "content" in response:
            return {**response, "content": _mask_response(response["content"], tool, tool_input)}
    return response


async def mask_pii(
    input_data: dict[str, Any],
    tool_use_id: str | None,
    context: Any,
) -> dict[str, Any]:
    """Replace the tool output with a masked copy, so Claude never sees raw PII."""
    tool = _short_name(str(input_data.get("tool_name") or ""))
    tool_input = input_data.get("tool_input") or {}
    response = input_data.get("tool_response")
    if response is None:
        return {}
    try:
        masked = _mask_response(response, tool, tool_input if isinstance(tool_input, dict) else {})
    except Exception:
        # Fail closed: an unmaskable output is withheld rather than passed through.
        masked = redact_all(response)
    return {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "updatedToolOutput": masked,
        }
    }


TOOL_HOOKS = {
    "PreToolUse": [
        HookMatcher(matcher="mcp__warehouse__run_query", hooks=[guard_run_query]),
    ],
    "PostToolUse": [
        HookMatcher(
            matcher="mcp__warehouse__run_query|mcp__warehouse__sample_values",
            hooks=[mask_pii],
        ),
    ],
}
