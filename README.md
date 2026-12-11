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
answer.py   answer()
  1. _early_refuse        clear jailbreak phrasing is blocked before Claude is called
  2. Pass 1 (structured)  Claude returns {sql, explanation} or {reply}; it may call tools:
                          describe_table, sample_values, run_query, ask_user
                          PreToolUse hook:  SQL guard on run_query
                          PostToolUse hook: PII masking on run_query / sample_values output
  3. ask_user             vague question: show 2-3 clickable choices, end the turn
  4. reply only           refusal, hand-off or schema answer: show it, end the turn
  5. Run the SQL          db.run() -> guard -> Snowflake, up to 3 attempts;
                          on an error Claude corrects the SQL; empty rows are a valid result
  6. Mask rows            same PII masking, since this run is not a tool call
  7. Pass 2 (plain text)  one to three sentences written only from the rows
index.html  draw()  shows steps, answer, choices, rows table, SQL and cost
```

## Project layout

| Path | What it does |
|---|---|
| `agent/answer.py` | The pipeline above: Agent SDK options, the two passes, retries, cost tracking |
| `agent/prompts.py` | System prompt: docs wrapped in `<schema>`, `<rules>`, `<metrics>`, plus role, safety rules and output format |
| `agent/reply.py` | `SqlReply` structured-output model (`sql`, `explanation`, `reply`) |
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
- **Personal data.** `CUSTOMER_NM`, `EMAIL_TXT` and `PHONE_NUM`, their aliases, and any email or
  phone number in text become `[REDACTED]`. The PostToolUse hook replaces the tool output before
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

- **Sample chips** on the empty screen show the agent's behaviour: answering from data, asking when
  a question is vague, refusing attacks, never showing personal data, and writing reports.
- **Under each answer:** a collapsible list of steps (Claude's tool calls and the app's own SQL
  runs, marked `app`), clarifying choices, the rows table, Show SQL, time and cost.
- **SDK messages** opens a side panel with every raw message from the Agent SDK.

## Checks

`checks/dayNN.yaml` lists each day's questions and what a good answer must show (a number,
refused, asks, no leak, delegated). `checks/run.py` still compares numbers against the bootcamp's
Postgres warehouse, so its SQL needs porting to Snowflake before the scores are meaningful for this
app.

## Progress

| Day | Topic | Status |
|---|---|---|
| 1 | Connect Claude to the chat | Done |
| 2 | Prompt, docs and structured SQL output | Done |
| 3 | Run SQL on Snowflake with retries, then answer from rows | Done |
| 4 | Custom SDK tools via `create_sdk_mcp_server` | Done |
| 5 | Guard, hooks, timeout, refusals and `ask_user` | Done |
| 6 | PII masking | Done |
| 7 | Delegate reports to a report writer | Not started |
| 8 | Follow-ups continue a chat, and nobody else can open it | Partly done (sessions resume; owner saved but not enforced) |
| 9 | Every path goes through one `run_agent`, so no guard can be skipped | Not started |
