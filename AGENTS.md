# AGENTS.md — Cursor development rules

## Project

**Talk-to-Your-Data Slackbot** — Slack agent that answers NL questions over read-only Postgres via PandasAI.

Read `PROJECT_CONTEXT.md` before changing architecture.

## Package layout

```
talk_to_your_data_slackbot/
├── slack/          # Bolt app, event handlers
├── intake/         # Parser, guardrails
├── orchestration/  # Router, dataset selection
├── reasoning/      # PandasAI execution
├── formatter/      # Slack response builder
├── data/           # Postgres + semantic model access
└── supporting/     # Queue, cache, audit log
```

## Conventions

- Python 3.10–3.11, Poetry for dependencies (`pyproject.toml`)
- Environment via `.env` (never commit); mirror keys in `.env.example`
- Subsystems stay importable; wire them in `main.py`, not cross-import deeply
- Read-only DB credentials only; no DDL/DML from agent paths
- Fail closed: return structured non-answers, never raw exceptions to Slack

## Build order (Plan mode)

1. `slack` — Bolt app, ack in thread
2. `supporting` — job queue + audit stub
3. `intake` — parser + guardrails
4. `data` — semantic YAML loader + Postgres pool
5. `orchestration` — router → `DatasetPlan`
6. `reasoning` — PandasAI `.chat()` wrapper
7. `formatter` — Analyst-style Slack reply
8. End-to-end in `main.py`

## Do not

- Run PandasAI inside the Slack HTTP handler (use queue/worker)
- Add datasets to the router without a semantic model entry
- Commit `.env`, `__pycache__`, `.venv`, or chart temp files
- Expand scope into multi-tenant or BI integrations without explicit ask

## Testing

- Prefer `tests/` for unit tests on parser, router, formatter
- Smoke-test one `.chat()` per dataset when semantic model changes

## Commands

```bash
poetry install
poetry run slackbot   # Socket Mode default; needs SLACK_APP_TOKEN (no ngrok)
poetry run pytest tests/ -q
```
