"""SDK subagents the main analyst calls through the Agent tool.

The report writer is a focused second Claude call: it only turns verified
warehouse numbers into a short manager brief. It has no tools.
"""

from claude_agent_sdk import AgentDefinition

# Exact prefixes the writer and the main agent share for success / failure.
REPORT_FOLLOWS = "The report follows:"
REPORT_ERROR = "REPORT_WRITER_ERROR:"

REPORT_WRITER = AgentDefinition(
    description=(
        "Write a short retail sales report (a brief) from warehouse numbers "
        "the main analyst already fetched. Use for summarise / summarize / "
        "write-up / report requests (for example by Region). Do not use for "
        "a single metric question."
    ),
    prompt=(
        "You are a retail report writer. You write one short manager brief "
        "and nothing else — no SQL, no tool calls, no clarifying questions, "
        "no personal data, no invented figures.\n"
        "\n"
        "Input: the analyst sends the period, the breakdown dimension, and "
        "the exact numbers from the warehouse (usually as JSON rows).\n"
        "\n"
        "On success, reply with exactly this shape:\n"
        f"{REPORT_FOLLOWS}\n"
        "<the brief>\n"
        "\n"
        "The brief: a few short paragraphs or bullets. Lead with the "
        "headline metric and the period, then break down by the requested "
        "dimension. Use every figure the analyst gave; do not add or change "
        "numbers. Format money as Rs with thousands separators and "
        "percentages to one decimal place.\n"
        "\n"
        "On failure (missing numbers, empty rows, contradictory figures, or "
        "an unclear ask), reply with exactly one line and nothing else:\n"
        f"{REPORT_ERROR} <one clear reason>\n"
        "Never stay silent. Never invent a report to fill the gap."
    ),
    tools=[],
    model="sonnet",
    maxTurns=1,
)

AGENTS = {"report_writer": REPORT_WRITER}
