# PROJECT_CONTEXT.md — Talk-to-Your-Data Slackbot

## Project Overview

The **Talk-to-Your-Data Slackbot** is an AI agent that lives in Slack and answers natural-language questions about internal company data. It is built for analysts, product managers, and marketers who need fast insights without writing SQL or opening dashboards.

Users mention the bot in a channel or DM, ask a question in plain English, and receive a trustworthy reply—a table, summary, or chart—with clear source metadata and elapsed time. When the system cannot answer safely, it responds with a helpful non-answer instead of guessing.

## System Scope

### In scope

- Slack as the only user interface (`@bot` mentions, thread replies)
- Parsing and guardrails on incoming questions
- Orchestration that routes each question to the correct dataset via a semantic model
- PandasAI as the reasoning layer over read-only Postgres (and materialized datasets)
- Formatted Slack responses with timing and trust metadata
- Synchronous analytics pipeline with audit logging stub (post-MVP: job queue and cache)

### Out of scope (initial release)

- Write access to production databases
- Cross-table joins outside semantic join hints and golden queries
- Replacing certified BI or financial close reporting
- Multi-tenant isolation beyond channel allowlists
- Separate BI tools (e.g. Looker) as data sources

## Architecture Summary

The system has four logical areas that work together in sequence:

1. **Slack (UI)** — Receives the user question and delivers the final answer in-thread.
2. **Slackbot service** — The application that processes each request:
   - **Intake** — Parser normalizes the Slack payload; guardrails enforce allowlists, safety, and rate limits.
   - **Orchestration** — Router reads the semantic model and selects the correct dataset for PandasAI.
   - **Reasoning** — PandasAI turns the question into a query and result (table or chart).
   - **Formatter** — Builds the Slack message users see (confirmation, timing, trust line, attachment).
3. **Data layer** — Read-only Postgres plus a versioned semantic model (YAML) that defines datasets, columns, and metrics.
4. **Supporting services (post-MVP)** — Job queue, response cache, and persistent audit log. MVP includes `supporting/audit.py` stub only.

Information flows in one direction for the happy path: **question → intake → orchestration → reasoning ↔ data → formatter → answer**. Failures at intake or routing return structured non-answers without calling PandasAI.

Reference diagram: [docs/talk-to-your-data-architecture.excalidraw](docs/talk-to-your-data-architecture.excalidraw)  
Full design: [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md)

## Key Inputs and Outputs

### Inputs

| Input | Description |
|-------|-------------|
| Slack event | User message text, `user_id`, `channel_id`, `thread_ts` |
| Semantic model | Dataset definitions, allowed columns, business metrics |
| Postgres / parquet | Read-only company data backing each dataset |
| Configuration | API keys, allowlists, timeouts (via environment) |

### Outputs

| Output | Description |
|--------|-------------|
| Slack thread reply | Short confirmation, table or chart, elapsed time |
| Trust metadata | Dataset name, read-only note, row count |
| Non-answer / clarification | When guardrails fail, routing is ambiguous, or data is missing |
| Audit record | `job_id`, user, dataset, outcome, latency |

## Design Rationale

| User need | How the design supports it |
|-----------|------------------------------|
| Fast answers | Immediate thread acknowledgment; analytics runs in the Bolt handler (queue post-MVP) |
| No SQL required | Router and semantic model hide physical tables from users |
| Trust | Every successful answer cites its dataset and scope; failures are explicit |
| Pleasant UX | Clarifications for vague questions; no stack traces in Slack |
| Production safety | Read-only database access, guardrails before LLM/DB calls, audit trail |

The design prioritizes **fail closed** over speculative answers: a wrong chart in a business channel is worse than a polite “I can’t answer that yet.”

Derived metrics (e.g. `total_revenue`) must exist in materialized data, not only in semantic YAML—validated during PandasAI quickstart exploration.

## Related

- Architecture diagram: [docs/talk-to-your-data-architecture.excalidraw](docs/talk-to-your-data-architecture.excalidraw)
- System design: [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md)
- PandasAI exploration: `../pandasai-quickstart-guide/`
