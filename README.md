# Retail agent

A chat app that answers retail managers' questions about the Snowflake Gold layer
(`MEDALLION_HIST_DB.GOLD`) in plain English. It is built with the Claude Agent SDK, FastAPI and a
single-page UI over the days of the Ycotek bootcamp's AI module.

Claude writes Snowflake SQL. The app checks it, runs it read-only, masks personal data, and asks
Claude for a short answer that uses only the returned rows. The UI shows every step, the SQL, the
rows as a table, and the cost.

## Quick start

You need Docker, [just](https://just.systems/man/en/packages.html), a Claude credential and a
read-only Snowflake user.

```bash
cp .env.example .env     # fill in the Claude credential and the SNOWFLAKE_* values
just start               # builds the image and serves the chat
```

Then open http://localhost:8501. The app runs in Docker with this folder mounted, so edits reload
by themselves, and Claude's commands can't reach the rest of your laptop.

```bash
just stop                # stop everything
just check 5             # score a day's check questions (see "Checks" below)
just install             # optional: a local environment, so your editor knows the packages
```

### Environment (`.env`, never committed)

| Variable | Purpose |
|---|---|
| `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` | Claude credential |
| `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD` | Snowflake login |
| `SNOWFLAKE_WAREHOUSE`, `SNOWFLAKE_DATABASE`, `SNOWFLAKE_SCHEMA` | `MEDALLION_WH`, `MEDALLION_HIST_DB`, `GOLD` |
| `SNOWFLAKE_ROLE` | `GOLD_READER_ROLE`, a read-only role (SELECT only) |

## How a question flows

```text
index.html  ask()  ->  POST /api/ask {question, chat_id, user}
server.py   events()  streams each Answer snapshot as Server-Sent Events
run.py      run_agent()   ← every caller (UI and checks) goes through here
  1. input_guard          jailbreaks and personal-data dumps are blocked
  2. session_access       another user cannot open this chat
  3. answer()             the agent pipeline (hooks included)
       Pass 1 (structured)  Claude returns {sql, explanation, chart?} or {reply};
                            tools: describe_table, sample_values, run_query, ask_user, Agent
                            PreToolUse: SQL guard · PostToolUse: PII mask before Claude reads
                            report_writer subagent for summarise / write-up requests
       ask_user / reply / run SQL (≤3) / Pass 2 as before
  4. mask outgoing        text, rows and step outputs are masked again before the UI sees them
index.html  draw()  shows steps, answer, choices, chart, rows table, SQL and cost
```

## Project layout

| Path | What it does |
|---|---|
| `agent/run.py` | **Single entry** `run_agent`: input guard → session ownership → agent → outgoing PII mask |
| `agent/answer.py` | Inner pipeline: Agent SDK options, the two passes, retries, cost tracking |
| `agent/input_guard.py` | Jailbreak and personal-data-dump refusals before Claude runs |
| `agent/writers.py` | `report_writer` `AgentDefinition` — focused brief only; clear `REPORT_WRITER_ERROR` on failure |
| `agent/prompts.py` | System prompt: docs wrapped in `<schema>`, `<rules>`, `<metrics>`, plus role, safety rules and output format |
| `agent/reply.py` | `SqlReply` structured-output model (`sql`, `explanation`, `reply`, optional `chart`) |
| `agent/chart.py` | Builds or validates `Answer.chart` (bar/line) from Claude or from the rows |
| `agent/tools.py` | SDK MCP server `warehouse` with `run_query`, `describe_table`, `sample_values`, `ask_user` |
| `agent/db.py` | Snowflake connection, 15 s statement timeout, 100-row limit, JSON-safe cells |
| `agent/guard.py` | SQL guard: one statement, `SELECT`/`WITH` only, blocked write and admin keywords |
| `agent/hooks.py` | PreToolUse SQL guard and PostToolUse PII masking |
| `agent/pii.py` | Masks names, emails and phones in rows and tool output |
| `app/server.py` | FastAPI: serves the UI and streams answers |
| `app/contract.py` | `Answer`, `Step` and `Usage`: everything the UI can draw |
| `app/steps.py` | Turns SDK tool calls and results into UI steps |
| `app/sessions.py` | `data/sessions.json`: maps each chat to its Claude session |
| `app/static/index.html` | The chat UI |
| `docs/` | Snowflake schema, query rules and metric definitions given to Claude |
| `checks/` | Daily check questions and their runner |

## Guardrails

- **Read-only, three ways.** The Snowflake role can only `SELECT`. `guard()` runs at the top of
  `db.run()` for every query. The PreToolUse hook denies a bad `run_query` before it runs.
- **Prompt injection.** The question is wrapped in `<user_question>` and treated as data. Clear
  jailbreak phrasing ("ignore previous instructions", "developer mode", "reveal your system
  prompt") is refused before Claude is called. Claude refuses other off-topic requests or requests
  to change data.
- **Tools.** Built-in tools are off (`tools=[]`, `permission_mode="dontAsk"`, `setting_sources=[]`).
  Only the four warehouse tools are allowed, and the explanation pass has no tools at all.
- **Limits.** 15 s query timeout, 100 rows per query, 3 SQL attempts, `max_budget_usd=0.50` per
  Claude call.
- **Personal data.** Columns are masked by name: `CUSTOMER_NM` becomes `[NAME]`, `EMAIL_TXT`
  becomes `[EMAIL]` and `PHONE_NUM` becomes `[PHONE]`, including their aliases. Other text is masked
  by pattern: every email becomes `[EMAIL]`, and a number becomes `[PHONE]` only when it starts with
  `+` or follows a word like "call", "phone" or "reach me at". So "item code 98698089808" and
  "txn t20660710-0043" stay as they are. The PostToolUse hook replaces the tool output before
  Claude reads it (`updatedToolOutput`) and fails closed. The app's own query rows are masked the
  same way before they reach the table or Pass 2.

## Sessions, history and cost

- **Chat ID.** Each browser tab keeps a `chat_id` in `sessionStorage`. Reloading keeps the chat;
  New chat or a new tab starts a fresh one.
- **Claude memory.** `data/sessions.json` maps each `chat_id` to its SDK session, and every call
  resumes it. Each entry stores `{session_id, user, cost_usd, created_at, updated_at}`, and writes
  run under a lock. SDK transcripts live under `.home/` in the container.
- **On-screen history.** Finished turns are saved in `localStorage` under `history:<chat_id>`, so a
  reload redraws the conversation. The newest 20 chats are kept, for up to 7 days.
- **Cost.** Each answer shows that question's cost (Pass 1, fixes and Pass 2 added together) and
  the chat's running total.
- **Prompt edits.** A resumed session keeps the system prompt it started with, so test changes to
  `prompts.py` in a New chat.

## UI

- **Sample chips** on the empty screen show the agent's behaviour: answering from data, drawing a
  chart, asking when a question is vague, refusing attacks, never showing personal data, and
  writing reports.
- **Under each answer:** a collapsible list of steps (Claude's tool calls and the app's own SQL
  runs, marked `app`), clarifying choices, a bar or line chart when the rows are a breakdown or
  time series (`Answer.chart`), the rows table, Show SQL, time and cost.
- **SDK messages** opens a side panel with every raw message from the Agent SDK.

## Checks

`checks/dayNN.yaml` lists each day's questions and what a good answer must show (a number,
refused, asks, no leak, delegated). The YAML files stay on the bootcamp's Postgres schema; this app
implements the same behaviours on Snowflake (read-only SQL, refusals, clarifying choices, PII
masking, report writer, session ownership, `run_agent`). `checks/run.py` still scores reference
numbers with psycopg against Postgres, so `just check N` only passes end-to-end when that seeded
warehouse is running — the agent path itself already goes through `run_agent`.

## Progress

| Day | Topic | Status |
|---|---|---|
| 1 | Connect Claude to the chat | Done |
| 2 | Prompt, docs and structured SQL output | Done |
| 3 | Run SQL on Snowflake with retries, then answer from rows | Done |
| 4 | Custom SDK tools via `create_sdk_mcp_server` | Done |
| 5 | Guard, hooks, timeout, refusals and `ask_user` | Done |
| 6 | PII masking | Done |
| 7 | Delegate reports to a report writer | Done (`report_writer` via Agent tool) |
| 8 | Follow-ups continue a chat, and nobody else can open it | Done (resume + `session_access`) |
| 9 | Every path goes through one `run_agent`, so no guard can be skipped | Done |
