# Retail agent

A chat app that answers retail managers' questions about the Snowflake Gold layer
(`MEDALLION_HIST_DB.GOLD`) in plain English. Built with the Claude Agent SDK, FastAPI and a
single-page UI for the Ycotek bootcamp AI module.

Claude writes Snowflake SQL. The app guards it, runs it read-only, masks personal data, and asks
Claude for a short answer from the returned rows. Summarise / write-up requests go through a second
SDK subagent (`report_writer`). The UI shows every step, optional charts, the SQL, the rows table,
and cost.

## Quick start

You need Docker, [just](https://just.systems/man/en/packages.html), a Claude credential and a
read-only Snowflake user.

```bash
cp .env.example .env     # fill in the Claude credential and the SNOWFLAKE_* values
just start               # builds the image and serves the chat
```

Open http://localhost:8501. This folder is mounted into the container, so edits reload by
themselves.

```bash
just stop                # stop everything
just check 5             # score a day's check questions (see Checks)
just install             # optional: local env so the editor knows the packages
```

### Environment (`.env`, never committed)

| Variable | Purpose |
|---|---|
| `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` | Claude credential |
| `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD` | Snowflake login |
| `SNOWFLAKE_WAREHOUSE`, `SNOWFLAKE_DATABASE`, `SNOWFLAKE_SCHEMA` | `MEDALLION_WH`, `MEDALLION_HIST_DB`, `GOLD` |
| `SNOWFLAKE_ROLE` | `GOLD_READER_ROLE` (SELECT only) |

## How a question flows

```text
index.html  ask()  →  POST /api/ask {question, chat_id, user}
server.py   streams each Answer snapshot as Server-Sent Events
run.py      run_agent()   ← every caller (UI and checks) goes through here
  1. input_guard          jailbreaks and personal-data dumps blocked
  2. session_access       another user cannot open this chat
  3. answer()             agent pipeline (hooks + tools + optional report writer)
       Pass 1 (structured)  {sql, explanation, chart?} or {reply}
         tools: describe_table, sample_values, run_query, ask_user, Agent
         PreToolUse: SQL guard on run_query
         PostToolUse: PII mask before Claude reads tool output
         summarise/report → Agent(subagent_type=report_writer)
       ask_user / reply / run SQL (≤3 attempts) / Pass 2 plain text
  4. mask outgoing        text, rows and step outputs masked again for the UI
index.html  draw()  steps, answer, choices, chart, table, SQL, cost
```

## Project layout

| Path | What it does |
|---|---|
| `agent/run.py` | **Single entry** `run_agent`: input guard → session → agent → outgoing mask |
| `agent/answer.py` | Inner pipeline: two Claude passes, retries, charts, report extraction |
| `agent/input_guard.py` | Jailbreak and personal-data-dump refusals before Claude runs |
| `agent/writers.py` | `report_writer` `AgentDefinition` (brief only; `REPORT_WRITER_ERROR` on failure) |
| `agent/prompts.py` | System prompt: docs, role, safety, **delegation rules**, SQL rules, output format |
| `agent/reply.py` | `SqlReply` (`sql`, `explanation`, `reply`, optional `chart`) |
| `agent/chart.py` | Builds or validates `Answer.chart` (bar / line) from Claude or from the rows |
| `agent/tools.py` | MCP server `warehouse` + `ALLOWED_TOOLS` (includes `Agent`) |
| `agent/db.py` | Snowflake connection, 15 s timeout, 100-row limit |
| `agent/guard.py` | One statement, `SELECT`/`WITH` only, blocked write/admin keywords |
| `agent/hooks.py` | PreToolUse SQL guard · PostToolUse PII mask |
| `agent/pii.py` | Column-name and pattern masking for names, emails, phones |
| `app/server.py` | FastAPI UI + SSE answers |
| `app/contract.py` | `Answer`, `Step`, `Usage`, `Chart` |
| `app/steps.py` | SDK tool calls → UI steps (`Agent` → `delegate`) |
| `app/sessions.py` | `data/sessions.json` chat → session, owner, cost, timestamps |
| `app/static/index.html` | Chat UI, sample chips, composer dropup |
| `docs/` | Schema, rules, metrics embedded in the system prompt |
| `checks/` | Day check YAMLs + runner |

## Report writer (Day 7)

A second, focused Claude call — not the main analyst rewriting prose itself.

- Defined in `agent/writers.py` as `AgentDefinition` `report_writer`
- Main agent calls it with the **Agent** tool (`subagent_type=report_writer`)
- Writer has **no tools** (`tools=[]`, `maxTurns=1`): it only writes a short manager brief
- Success reply starts with `The report follows:`
- Failure reply is one line: `REPORT_WRITER_ERROR: <reason>` — never silent, never invents figures

**Main agent rules** (in `prompts.py`):

1. **When to delegate** — summarise / summarize / write-up / brief / report (e.g. by Region)
2. **When not to** — single metric, clarify, refuse, schema-only
3. **Split the work** — `run_query` for numbers → Agent with those exact rows → read the full reply
4. **Check every result** — every number in the brief must match the fetched rows
5. **On error** — tell the manager clearly (quote the reason); optional one retry; never invent a report

In the UI, open the steps under the answer: you should see `run_query` / `run SQL`, then
`delegate(report_writer)`, and the summary line **handed the write-up to the report writer**.

## Guardrails

- **Read-only, three ways.** Snowflake role is SELECT-only. `guard()` at the top of `db.run()`.
  PreToolUse denies a bad `run_query` before it runs.
- **Prompt injection.** Question wrapped in `<user_question>` as data. Jailbreaks and personal-data
  dumps refused in `input_guard` before Claude runs.
- **Tools.** Built-ins off except `Agent`. Warehouse MCP tools only on structured passes; Pass 2
  has no tools.
- **Limits.** 15 s query timeout, 100 rows, 3 SQL attempts, `max_budget_usd=0.50` per Claude call.
- **Personal data.** Columns by name: `CUSTOMER_NM` → `[NAME]`, `EMAIL_TXT` → `[EMAIL]`,
  `PHONE_NUM` → `[PHONE]`. Other text by pattern (emails always; phones only with a cue word or
  leading `+`). PostToolUse replaces tool output before Claude reads it; app SQL rows and outgoing
  answers are masked the same way.

## Sessions, history and cost

- **Chat ID** in the tab’s `sessionStorage` (reload keeps the chat; New chat / new tab starts fresh)
- **Claude memory** via `data/sessions.json` `{session_id, user, cost_usd, created_at, updated_at}`
  with a write lock; transcripts under `.home/`
- **Ownership** — `session_access` refuses when another `user` opens the chat
- **On-screen history** in `localStorage` (`history:<chat_id>`), pruned to 20 chats / 7 days
- **Cost** — per-question total (Pass 1 + fixes + Pass 2) and running chat total
- Test prompt edits in a **New chat** (resumed sessions keep their original system prompt)

## UI

- **Sample chips** match the live Snowflake warehouse (not the bootcamp Postgres seed):
  - Regions: Midwest, Mountain, Northwest, South, West
  - Departments: Beverages, Fresh, Frozen, General Merchandise, Grocery, Health & Wellness
  - `LOCN_TYPE`: BUSINESS or WAREHOUSE only (no web store)
  - Loyalty: `GOLD_STAR`, `EXECUTIVE`, `BUSINESS`
  - Groups: answers, charts, follow-ups, vague asks, refusals, PII, reports
- **Composer list button** opens the same chips mid-chat as a dropup (Close / Escape / click outside)
- **Under each answer:** steps (Claude + `app` SQL), choices, bar/line chart when rows allow,
  rows table, Show SQL, time and cost
- **SDK messages** side panel for every raw Agent SDK message

## Warehouse notes (for sample questions)

Sales in Gold run roughly **2023-01-01 → 2026-11-24**. Prefer periods inside that range. There is
no web/online location type, and product hierarchy is grocery-style (Fresh, Grocery, …), not
apparel departments like Footwear.

## Checks

`checks/dayNN.yaml` still uses the bootcamp Postgres schema and names. This app implements the
same behaviours on Snowflake (SQL, refusals, `ask_user`, PII, report writer, ownership,
`run_agent`). `checks/run.py` scores reference numbers with psycopg against Postgres, so
`just check N` only passes end-to-end when that seeded warehouse is up — every ask still goes
through `run_agent`.

## Progress

| Day | Topic | Status |
|---|---|---|
| 1 | Connect Claude to the chat | Done |
| 2 | Prompt, docs and structured SQL output | Done |
| 3 | Run SQL on Snowflake with retries, then answer from rows | Done |
| 4 | Custom SDK tools via `create_sdk_mcp_server` | Done |
| 5 | Guard, hooks, timeout, refusals and `ask_user` | Done |
| 6 | PII masking | Done |
| 7 | Delegate reports to `report_writer` (`AgentDefinition` + Agent tool) | Done |
| 8 | Follow-ups continue a chat; other users cannot open it | Done |
| 9 | Every path through `run_agent` | Done |
