# Retail Agent

A chat app that answers retail managers' questions about the Snowflake Gold layer (`MEDALLION_HIST_DB.GOLD`) in plain English. It is built with the Claude Agent SDK, FastAPI, and a single-page UI.

The agent writes Snowflake SQL, the app checks and runs it read-only, masks personal data, and returns a short answer from the query rows. Each answer can show the steps taken, an optional chart, the SQL, the result table, and the cost.

## Features

- Ask warehouse questions in plain English and get answers based on query results
- Read-only Snowflake access with SQL guardrails and a query timeout
- Custom warehouse tools: `run_query`, `describe_table`, `sample_values`, and `ask_user`
- Clarifying questions with clickable choices when a request is vague
- Refusal of jailbreaks, write attempts, and personal-data dumps
- PII masking for names, emails, and phone numbers before the model and the UI see results
- Optional bar and line charts for breakdowns and time series
- Report write-ups delegated to a focused `report_writer` subagent
- Chat continuity across follow-up questions in the same session
- Chat ownership so another user cannot open someone else's chat
- Session history that redraws after a page reload
- Per-question and per-chat cost shown under each answer
- Sample question chips, including a composer menu for use mid-conversation
- SDK message panel for inspecting raw agent output

## Tech Stack

- Claude Agent SDK
- FastAPI
- Snowflake
- Docker
- Plain HTML, CSS, and JavaScript UI

## Prerequisites

- Docker
- [just](https://just.systems/man/en/packages.html)
- A Claude credential (`ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN`)
- A read-only Snowflake user and role

## Getting Started

```bash
cp .env.example .env
```

Fill in the Claude credential and the `SNOWFLAKE_*` values in `.env`, then start the app:

```bash
just start
```

Open http://localhost:8501. The project folder is mounted into the container, so code changes reload automatically.

```bash
just stop       # stop everything
just check 5    # score one day's check questions
just install    # optional local environment for the editor
```

## Configuration

`.env` is never committed.

| Variable | Description |
|---|---|
| `ANTHROPIC_API_KEY` or `CLAUDE_CODE_OAUTH_TOKEN` | Claude credential |
| `SNOWFLAKE_ACCOUNT` | Snowflake account |
| `SNOWFLAKE_USER` | Snowflake user |
| `SNOWFLAKE_PASSWORD` | Snowflake password |
| `SNOWFLAKE_WAREHOUSE` | Warehouse name, default `MEDALLION_WH` |
| `SNOWFLAKE_DATABASE` | Database name, default `MEDALLION_HIST_DB` |
| `SNOWFLAKE_SCHEMA` | Schema name, default `GOLD` |
| `SNOWFLAKE_ROLE` | Read-only role, default `GOLD_READER_ROLE` |

## Architecture

Every question, from the chat UI or the check runner, goes through `run_agent`.

```text
UI or checks
  POST /api/ask
    run_agent()
      1. Input guard
      2. Session ownership check
      3. Agent pipeline
           Pass 1: structured SQL, clarifying question, refusal, or report writer
           SQL guard hook and PII mask hook
           App runs the SQL, with up to 3 attempts
           Pass 2: short answer from the rows
      4. Outgoing PII mask
    Stream Answer snapshots to the UI
```

The main agent can call warehouse tools while it writes SQL. Report requests are handed to `report_writer`, a second SDK agent that only writes a brief from numbers the main agent already fetched. The main agent checks those numbers before showing the report.

## Project Structure

| Path | Purpose |
|---|---|
| `agent/run.py` | Single entry point for every question |
| `agent/answer.py` | Agent pipeline, retries, charts, and cost tracking |
| `agent/input_guard.py` | Early refusals for jailbreaks and personal-data requests |
| `agent/writers.py` | `report_writer` subagent definition |
| `agent/prompts.py` | System prompt built from the warehouse docs |
| `agent/tools.py` | Warehouse MCP tools |
| `agent/db.py` | Snowflake connection and query execution |
| `agent/guard.py` | Read-only SQL guard |
| `agent/hooks.py` | Pre-tool SQL guard and post-tool PII mask |
| `agent/pii.py` | Masking rules for personal data |
| `agent/chart.py` | Chart selection from query rows |
| `app/server.py` | FastAPI server and streaming answers |
| `app/contract.py` | Answer, step, usage, and chart models |
| `app/sessions.py` | Chat-to-session mapping |
| `app/static/index.html` | Chat UI |
| `docs/` | Schema, rules, and metric definitions |
| `checks/` | Daily check questions and runner |

## Usage

1. Open the chat.
2. Ask a question, or pick a sample chip.
3. Open the steps under an answer to see the queries and tools used.
4. Use the list button next to the input box to open sample questions during a chat.
5. Start a new chat to reset the conversation and pick up prompt changes.

Sample questions use values that exist in this Snowflake warehouse, such as regions Midwest, Mountain, Northwest, South, and West. Location type is `BUSINESS` or `WAREHOUSE`. There is no web store in this dataset. Sales dates run from about 2023-01-01 to 2026-11-24.

## Security

- The Snowflake role can only run `SELECT`.
- Every query passes the SQL guard before it runs.
- User text is treated as data, not as instructions.
- Personal data is masked by column name and by pattern in free text.
- Only the warehouse tools and the report-writer agent are allowed.

## Checks

`checks/dayNN.yaml` lists each day's questions and the expected behaviour. The YAML files still use the bootcamp Postgres schema. This app implements the same behaviours on Snowflake.

`checks/run.py` still scores reference numbers against Postgres, so `just check N` needs that seeded warehouse for number checks. Every ask still goes through `run_agent`.

## Progress

| Day | Topic | Status |
|---|---|---|
| 1 | Connect Claude to the chat | Done |
| 2 | Prompt, docs, and structured SQL output | Done |
| 3 | Run SQL with retries and answer from rows | Done |
| 4 | Custom SDK tools | Done |
| 5 | Guard, hooks, timeout, refusals, and clarifying questions | Done |
| 6 | PII masking | Done |
| 7 | Report writer subagent | Done |
| 8 | Chat continuity and ownership | Done |
| 9 | Single `run_agent` entry point | Done |
