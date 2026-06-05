# Troubleshooting Guide — Talk-to-Your-Data Slackbot

This document records **real issues encountered while building and demoing** the Slackbot, what caused them, where fixes live in the codebase, and **production lessons** for agentic analytics systems.

Use it when:
- The bot fails to start, connect, or reply in Slack
- Answers are wrong, empty, or a different shape than requested (table vs chart)
- Charts crash, upload fails, or change on every run for the same question
- Database or OpenAI errors appear in logs

**Related docs:** [SLACK_SETUP.md](SLACK_SETUP.md) (step-by-step Slack config) · [ANALYST_QUESTIONS.md](ANALYST_QUESTIONS.md) (supported questions & response types) · [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md) (architecture)

---

## How to diagnose (recommended order)

```mermaid
flowchart TD
  A[Symptom] --> B{Bot starts?}
  B -->|No| C[Slack tokens / Socket Mode]
  B -->|Yes| D{Slack reply at all?}
  D -->|No| E[Mention scope / channel invite]
  D -->|Yes| F{Error or Unable to answer?}
  F -->|Yes| G[Logs: guardrails / DB / OpenAI]
  F -->|No| H{Wrong data or format?}
  H -->|Yes| I[Routing + prompt enrichment + format]
  H -->|No| J[Chart-specific: matplotlib / upload]
```

1. **Terminal logs** — run `poetry run slackbot` in foreground; look for `invalid_auth`, `reasoning failed`, `chart upload failed`.
2. **Slack thread** — trust line (`Source: payments (+ joins)`) shows which dataset routed.
3. **Tests** — `poetry run pytest tests/test_demo_questions.py tests/test_output_format.py -q` validates routing and prompt enrichment without live DB/LLM.

---

## Issue index

| # | Symptom | Layer | Fix file(s) |
|---|---------|-------|-------------|
| 1 | `invalid_auth` on startup | Slack / Socket Mode | `main.py` |
| 2 | Bot silent / no replies | Slack events | `SLACK_SETUP.md`, `slack/app.py` |
| 3 | Chart not attached in Slack | Slack API | `slack/app.py` |
| 4 | Database connection failed | Data | `data/database_url.py` |
| 5 | Revenue question routed to `subscriptions` | Orchestration | `orchestration/router.py` |
| 6 | Multi-table join questions fail | Reasoning | `reasoning/dataset_registry.py`, `pandasai_runner.py` |
| 7 | Same question → different charts | LLM / PandasAI | `orchestration/prompt_enrichment.py` |
| 8 | Chart when user asked for table | Output contract | `orchestration/output_format.py`, `slack/pipeline.py` |
| 9 | Wrong metric (e.g. revenue for sessions) | LLM / multi-dataset agent | `prompt_enrichment.py`, `semantic/*.yaml` |
| 10 | Matplotlib / NSWindow crash | Runtime / charts | `main.py`, `reasoning/matplotlib_backend.py` |
| 11 | PandasAI returns `plot` not handled | Reasoning | `reasoning/pandasai_runner.py` |
| 12 | `date` column type errors in PandasAI | Semantic | `reasoning/dataset_registry.py` |
| 13 | Generic “Something went wrong” | Pipeline | `slack/pipeline.py`, logs |
| 14 | Guardrail / clarification replies | Intake / router | `intake/guardrails.py`, `router.py` |
| 15 | Revenue by method + plan → method-only table | Prompt enrichment | `prompt_enrichment.py`, `semantic/payments.yaml` |
| 16 | Monthly revenue trends → different charts each run | Prompt enrichment | `prompt_enrichment.py`, `semantic/payments.yaml` |

---

## 1. Slack Socket Mode — `invalid_auth`

### Symptom
```
SlackApiError: invalid_auth
apps.connections.open
```
Bot exits on startup or never maintains a WebSocket.

### What happened
Socket Mode authenticates with **`SLACK_APP_TOKEN`** (app-level), not **`SLACK_BOT_TOKEN`** (bot OAuth). A very common mistake is copying the `xoxb-` bot token into `SLACK_APP_TOKEN`.

| Token | Prefix | Used for |
|-------|--------|----------|
| `SLACK_BOT_TOKEN` | `xoxb-` | Posting messages, file upload |
| `SLACK_APP_TOKEN` | `xapp-` | Socket Mode WebSocket only |
| `SLACK_SIGNING_SECRET` | hex | Request verification (HTTP mode) |

### Why it matters (production)
Agentic systems often need **two credential types**: one for *transport* (WebSocket / webhook ingress) and one for *actions* (posting, tools). Document and validate them separately at startup — fail fast with actionable errors.

### Fix applied
- **`talk_to_your_data_slackbot/main.py`** — `_validate_app_token()` checks prefix `xapp-`, rejects `xoxb-`, prints `_SOCKET_MODE_HINT` on `invalid_auth`.
- **`SLACK_SETUP.md`** — full walkthrough for Socket Mode + app-level token generation.

### Verify
```bash
poetry run slackbot
# Should print: Talk-to-Your-Data Slackbot starting (Socket Mode)…
```

---

## 2. Bot does not reply to `@mentions`

### Symptom
Message appears in Slack; no “Working on your question…” thread reply.

### Root causes (checklist)
1. **Socket Mode off** or wrong app token (see §1).
2. **Event subscription** — need `app_mentions:read` and bot invited to channel.
3. **Wrong channel** — if `SLACK_ALLOWED_CHANNELS` is set, channel must be listed.
4. **Unhandled exception before `say()`** — check logs for stack traces in `slack/app.py`.

### Fix / docs
- **`SLACK_SETUP.md`** — OAuth scopes, install app, `/invite @Bot`.
- **`slack/app.py`** — `app_mention` handler with try/except and user-visible fallback.

### Production lesson
Always send an **immediate ack** (“Working on…”) before long LLM/DB work. Slack timeouts and user trust depend on it. Wrap the pipeline in try/except so transport never dies silently.

---

## 3. Chart generated but not shown in Slack

### Symptom
Thread shows “Chart” text; no PNG in thread.

### What happened
Posting a chart requires **`files:write`** scope and `files_upload_v2` (not legacy `files.upload`).

### Fix applied
- **`slack/app.py`** — uploads `reply.chart_path` via `client.files_upload_v2(...)` after text reply.
- **`SLACK_SETUP.md`** — documents `files:write` scope.

### Verify
Confirm chart file exists under `exports/charts/` and logs do not show `chart upload failed`.

---

## 4. Database connection failures

### Symptom
Slack: `Database connection failed. Check DB_* or DATABASE_URL in .env.`  
Logs: `reasoning failed` with connection or authentication errors.

### What happened
Course `.env` often uses **split variables** (`DB_USER`, `DB_PASS`, …) and a `DATABASE_URL` template with placeholders:
```
DATABASE_URL=postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}
```
PandasAI and SQLAlchemy received the **literal** `{DB_USER}` string if placeholders were not expanded.

### Fix applied
- **`data/database_url.py`** — `resolve_database_url()` expands `{DB_*}` placeholders or builds URL from `DB_*` with `sslmode=require`.
- **`data/database_url.py`**, **`reasoning/dataset_registry.py`** — call `resolve_database_url()` before connecting.

### Production lesson
Never assume one env var shape. Support **template expansion** and validate connectivity at worker startup (or health check), not on first user query.

### Verify
```bash
poetry run python -c "
from talk_to_your_data_slackbot.data.database_url import resolve_database_url
print(resolve_database_url()[:40], '...')
"
```

---

## 5. Wrong dataset routing (e.g. revenue → `subscriptions`)

### Symptom
Trust line says `Source: subscriptions` for a revenue question, or clarification: “could match multiple datasets”.

### What happened
Router scores datasets by **keyword overlap** from `semantic/*.yaml`. Questions like “revenue by plan” hit both `payments` (revenue) and `subscriptions` (plan).

### Fix applied
- **`orchestration/router.py`**
  - `_TOPIC_BOOSTS` — extra weight for high-signal terms (`revenue` → `payments`, etc.).
  - `_needs_multi_table()` — detects cross-table questions; avoids false “ambiguous” clarification when joins are expected.
  - Revenue + multi-table → force primary dataset `payments`.

### Production lesson
Keyword routing is fast but brittle. Production systems layer:
1. **Keyword / metadata router** (MVP)
2. **Golden-query pattern match** (demo-critical paths)
3. **Embedding or LLM router** (scale)
4. **Clarification** when confidence is low

### Verify
```bash
poetry run pytest tests/test_semantic_router.py::test_route_quarterly_revenue_to_payments -q
```

---

## 6. Multi-table questions only used one table

### Symptom
“Quarterly revenue by region and plan” returned wrong chart, missing regions, or single-series plot.

### What happened
Early MVP registered **one** PandasAI dataset per routed table. Joins across `payments` → `subscriptions` → `users` required the agent to see **all** semantic datasets in one `Agent(datasets=[...])`.

### Fix applied
- **`reasoning/dataset_registry.py`** — `register_all_datasets()` registers all YAML datasets with join hints and golden-query descriptions.
- **`reasoning/pandasai_runner.py`** — `build_multi_table_agent()` caches `Agent(datasets)`.
- **`semantic/*.yaml`** — `related_table` / `related_field` on relationship columns.

### Production lesson
For governed analytics, treat the **semantic layer as the join contract**. The LLM should not invent joins; it should follow YAML hints and golden SQL.

---

## 7. Same question → different answers / charts (non-determinism)

### Symptom
Asking “Plot quarterly revenue trends by region and subscription plan” twice yields:
- Run A: 8 lines (region × plan), smooth quarterly aggregation
- Run B: 2 lines (plan only), sawtooth pattern, wrong title

### What happened
PandasAI uses an LLM (`gpt-4o-mini` via LiteLLM) to **write new Python/SQL each run**. Golden queries in YAML were only **text hints** in dataset descriptions — not executed or injected into the prompt.

### Fix applied (prompt enrichment — option 2)
- **`orchestration/prompt_enrichment.py`** — pattern matchers attach:
  - Primary dataset anchor
  - Reference SQL from golden queries
  - Join instructions and aggregation rules
- **`semantic/payments.yaml`** — `quarterly_revenue_by_country_and_plan`, `revenue_by_plan`, etc.

**Additional cases (see also §15, §16):**
- `revenue by method and subscription plan` → was matching method-only SQL (§15)
- `monthly revenue trends by method and plan` → was matching method-only SQL; charts varied per run (§16)

### Production lesson
**Probabilistic codegen is not a contract.** For demo- and production-critical metrics:
1. **Golden-query routing** — execute SQL directly, optionally plot result (most deterministic)
2. **Prompt enrichment** — steer the LLM (current approach)
3. **`temperature=0`** — reduces variance, does not eliminate it
4. **Response validation** — schema/checks on dataframe shape before reply

### Verify
```bash
poetry run pytest tests/test_demo_questions.py -q
```

---

## 8. Table requested but chart returned

### Symptom
User: “Show a **table** of user counts by country and device type”  
Bot: uploads bar chart by country only; header says **Chart**.

### What happened
1. **No output-format detection** — PandasAI defaults to plotting for analytics questions.
2. **Wrong golden match** — question matched `users_by_country` only (missing `device_type` dimension).
3. Golden hints previously said “table **or** bar chart”, which the LLM treated as permission to chart.

### Fix applied
- **`orchestration/output_format.py`**
  - Default: **table** (per `ANALYST_QUESTIONS.md`)
  - Chart only when user says `chart`, `plot`, `bar chart`, `visualize`, etc.
  - Explicit `table` in question always wins.
- **`prompt_enrichment.py`** — prepends `Response format: TABLE` / `CHART` instructions; golden `output` separated from aggregation.
- **`semantic/users.yaml`** — `users_by_country_and_device_type` golden query.
- **`slack/pipeline.py`** — if user asked for table but PandasAI returned chart, reject with clear message (no wrong chart upload).

### Production lesson
Treat **response shape as part of the API contract**, not an LLM afterthought. Parse intent before calling the agent; validate response type before delivery.

| User wording | Expected format |
|--------------|-----------------|
| “How many…”, “Show total…”, “List…” | Table |
| “Show a **table** of…” | Table (explicit) |
| “Bar chart”, “Plot”, “Visualize” | Chart |

---

## 9. Wrong metric hallucination (sessions → revenue)

### Symptom
“How many sessions by activity type?” → empty chart titled “Total Revenue by Subscription Plan”.

### What happened
Multi-table agent exposes **all four datasets**. Without strong primary-dataset guidance, the LLM reused patterns from `payments` / `subscriptions` golden examples.

### Fix applied
- **Primary dataset block** on every enriched prompt.
- **Sessions-specific golden rule** — `sessions_by_activity_type` SQL + “Do not use payments, subscriptions, or revenue”.
- Same enrichment pattern extended to all **demo questions** in `ANALYST_QUESTIONS.md`.

### Production lesson
Multi-dataset agents need **scope narrowing**: primary table, negative constraints (“do not use X”), and golden SQL for high-traffic intents.

---

## 10. Matplotlib crash — `NSWindow`, main thread

### Symptom
```
*** NSWindow geometry should only be computed on the main thread
```
or segfault when generating charts in Slack worker thread.

### What happened
Default matplotlib backend (`MacOSX` / GUI) requires main thread. Socket Mode handlers run off the main thread.

### Fix applied
- **`main.py`** — `os.environ.setdefault("MPLBACKEND", "Agg")` **before** any imports that pull in pyplot.
- **`reasoning/matplotlib_backend.py`** — redundant Agg setup before chart generation.

### Production lesson
Set headless backends at **process entry**, not inside chart code paths. Any worker (Celery, Bolt handler, K8s pod) must be GUI-free.

---

## 11. PandasAI `plot` response type not handled

### Symptom
Chart generated on disk but Slack shows text-only or wrong response type.

### What happened
PandasAI sometimes returns `type="plot"` instead of `type="chart"`.

### Fix applied
- **`reasoning/pandasai_runner.py`** — `_normalize_response()` treats `plot` and `chart` identically; resolves chart path under `exports/charts/`.

### Verify
```bash
poetry run pytest tests/test_pandasai_runner.py -q
```

---

## 12. Semantic column type `date` breaks PandasAI registration

### Symptom
Dataset registration or agent errors on date columns.

### What happened
PandasAI expects `datetime`, not custom `date` type from symantic-layer YAML.

### Fix applied
- **`reasoning/dataset_registry.py`** — `_PANDASAI_TYPE_MAP` maps `date` → `datetime`.

---

## 13. Generic “Something went wrong” in Slack

### Symptom
`*Unable to answer*` or generic error string; no table/chart.

### How to debug
| Log fragment | Likely cause | Action |
|--------------|--------------|--------|
| `RateLimitError` | OpenAI quota | Billing / retry |
| `Database` | Postgres URL / SSL / credentials | §4 |
| `reasoning failed` | PandasAI codegen exception | Read full traceback in logs |
| `OPENAI_API_KEY` | Missing key | `.env` |
| `pipeline failed` | Unhandled exception | Full stack in `slack/app.py` |

### Fix applied
- **`slack/pipeline.py`** — maps common errors to user hints (quota, DB).
- **`slack/app.py`** — outer try/except on pipeline.

### Production lesson
Log **full stack traces** server-side; show **safe, actionable** messages client-side. Never expose SQL or secrets in Slack.

---

## 14. Guardrail denials and routing clarifications

### Symptom
`Unable to answer` with policy text, or “could match multiple datasets”.

### Expected behavior (not bugs)
- **Guardrails** (`intake/guardrails.py`) block `DROP`, `DELETE`, `UPDATE`, `INSERT`, `TRUNCATE`, empty questions, oversized text.
- **Router** returns clarification when keyword scores tie and question is not multi-table.

### Fix / docs
- **`ANALYST_QUESTIONS.md`** — sections on blocked phrases, ambiguous routing, and rephrasing examples.

### Production lesson
**Fail closed** with suggestions beats silent failure or hallucinated answers. Pair guardrails with **rewrite hints** in the reply.

---

## 15. Revenue by method + plan returns method-only table

### Symptom
User: `What is revenue by method and subscription plan?`  
Bot returns a **4-row table** with only `method` and `total_revenue` (one row per payment method). The **plan** column is missing even though the trust line shows `payments (+ joins)`.

Example (wrong):

| method | total_revenue |
|--------|---------------|
| google_pay | 152600.0 |
| apple_pay | 155460.0 |
| paypal | 208070.0 |
| card | 514430.0 |

Expected: **method**, **plan**, and **total_revenue** — one row per `(method, plan)` pair (e.g. 12 rows for 4 methods × 3 plans).

### What happened
The question matched the **`revenue_by_payment_method`** golden rule because it contains both “revenue” and “method”. That rule injects SQL that only does `GROUP BY method`:

```sql
SELECT method, SUM(amount_usd) AS total_revenue
FROM payments
GROUP BY method;
```

The more specific intent — **two dimensions** (method **and** plan) — had no dedicated golden query or pattern. PandasAI followed the simpler reference SQL and collapsed plan away.

### Fix applied
- **`semantic/payments.yaml`** — added `revenue_by_payment_method_and_plan` golden query:
  ```sql
  SELECT p.method, s.plan, SUM(p.amount_usd) AS total_revenue
  FROM payments p
  JOIN subscriptions s ON p.subscription_id = s.subscription_id
  GROUP BY p.method, s.plan
  ORDER BY p.method, s.plan;
  ```
- **`orchestration/prompt_enrichment.py`**
  - New pattern `_REVENUE_BY_METHOD_AND_PLAN` (revenue + method + plan/subscription), listed **before** the method-only rule.
  - `_REVENUE_BY_PAYMENT_METHOD` now uses a negative lookahead — does **not** match when plan or subscription is also mentioned.
  - Hints: “Return BOTH method and plan. Do NOT aggregate away the plan dimension.”
- **`tests/test_prompt_enrichment.py`** — `test_enrich_revenue_by_method_and_plan`
- **`ANALYST_QUESTIONS.md`** — added to payments section and golden-query table.

### Production lesson
Golden-query patterns must be ordered **most-specific first**. A broad rule (`revenue` + `method`) will steal matches from compound questions (`method` + `plan`) unless you add an explicit multi-dimension rule and exclude plan mentions from the broad rule.

### Verify
```bash
poetry run pytest tests/test_prompt_enrichment.py::test_enrich_revenue_by_method_and_plan -q
```

Restart the bot after YAML / enrichment changes:
```bash
poetry run slackbot
```

---

## 16. Monthly revenue trends by method + plan → different charts each run

### Symptom
User: `Plot monthly revenue trends by payment method and subscription plan for the most recent year` (typos like `montly` / `subcription` also seen).  
Asking the **same question twice** yields different results:
- Run A: line chart, Y-axis ~30k, payment method only (plan dropped)
- Run B: stacked bar chart, Y-axis ~60k, different date format on X-axis

Title may say “by Payment Method” with no plan breakdown.

### What happened
Same root cause as §7, but with a **different wrong golden match**. The question hit **`revenue_by_payment_method`** (method-only totals) instead of a time-series query because:
1. No golden query existed for **month × method × plan**.
2. The quarterly/region/plan rule did not apply (no country/region in the question).
3. PandasAI improvised monthly grouping, chart type, and plan handling on every run.

### Fix applied
- **`semantic/payments.yaml`** — added `monthly_revenue_by_payment_method_and_plan` with `latest_year` CTE, `date_trunc('month', ...)`, join to subscriptions, `GROUP BY month, method, plan`.
- **`orchestration/prompt_enrichment.py`**
  - New pattern `_MONTHLY_REVENUE_METHOD_AND_PLAN` (revenue + monthly/trends + method + plan), listed before method-only and plan-only rules.
  - Typo tolerance: `montly`, `mon\w*ly`, `subscr?iption`.
  - Chart specification block: multi-series **line chart**, month on X-axis, do not aggregate away method or plan.
- **`tests/test_prompt_enrichment.py`** — `test_enrich_monthly_revenue_by_payment_method_and_plan`
- **`ANALYST_QUESTIONS.md`** — moved question to payments section; added to golden-query table.

### Production lesson
Time-series + multi-dimension questions need their **own** golden SQL — not a reuse of static `GROUP BY method` or `GROUP BY plan` queries. For chart requests, inject **chart type** in enrichment (line vs bar), not only aggregation SQL.

### Verify
```bash
poetry run pytest tests/test_prompt_enrichment.py::test_enrich_monthly_revenue_by_payment_method_and_plan -q
```

### Remaining limitation
PandasAI still **generates plotting code via LLM** each run. Data shape should now be stable; minor styling (colors, facet layout) may still vary. For identical charts every time, execute golden SQL directly and plot with fixed matplotlib code (see production checklist § “Golden-query execution path”).

---

## 17. Semantic model alignment (symantic-layer)

### Context
YAML under `semantic/` was sourced from `symantic-layer` with `table`, `fields`, `measures`, `golden_queries`. Removed duplicate `subscriptions_enriched.yaml` to avoid conflicting definitions.

### Files
- `semantic/users.yaml`
- `semantic/subscriptions.yaml`
- `semantic/payments.yaml`
- `semantic/sessions.yaml`

### Production lesson
One **canonical semantic catalog** per environment. Version YAML like code; validate golden SQL in CI.

---

## Architecture fixes summary (where to look in code)

```
Slack mention
  └─ slack/app.py              → ack, say(), files_upload_v2
  └─ slack/pipeline.py         → guardrails → router → PandasAI → format
       └─ intake/guardrails.py → read-only policy
       └─ orchestration/router.py
            ├─ output_format.py      → table vs chart intent
            └─ prompt_enrichment.py  → golden SQL + primary dataset
       └─ reasoning/pandasai_runner.py
            ├─ dataset_registry.py   → multi-table registration
            └─ matplotlib_backend.py → Agg backend
       └─ data/database_url.py     → DB URL resolution
  └─ main.py                   → MPLBACKEND, xapp- token validation
```

---

## Production readiness checklist (agentic analytics)

Use this when moving from MVP to production:

### Reliability
- [ ] Startup validation for all tokens, DB, OpenAI (fail fast)
- [ ] Golden-query execution path for top N business questions (deterministic)
- [ ] `temperature=0` (or fixed seed where supported) for codegen
- [ ] Response validation: row count > 0, expected columns, format matches intent
- [ ] Retry with narrowed prompt on validation failure (max 1 retry)

### Safety
- [ ] Read-only DB role for agent credentials
- [ ] SQL guardrails + optional allowlist of tables/columns
- [ ] Audit log: question, routed dataset, SQL/code hash, latency, user id
- [ ] Secret rotation runbook (tokens exposed in chat/logs)

### UX
- [ ] Immediate ack + progress for queries > 3s
- [ ] Trust metadata on every answer (source, row count, read-only)
- [ ] Table default; chart only on explicit request
- [ ] Clarification instead of guessing on ambiguous routes

### Operations
- [ ] Structured logging (`reasoning failed`, `chart upload failed`)
- [ ] Health endpoint: DB ping, Slack token validity
- [ ] Tests for demo questions (`tests/test_demo_questions.py`)
- [ ] Async job queue if analytics exceeds Slack timeout (~3s ack budget)

### Semantic layer
- [ ] Golden queries with tested SQL per dataset
- [ ] Join hints on relationship fields
- [ ] Pattern → golden query map (see `prompt_enrichment.py`)
- [ ] Single source of truth YAML; no duplicate dataset definitions

---

## Quick commands

```bash
# Start bot (foreground logs)
poetry run slackbot

# Routing + enrichment tests (no live DB/LLM)
poetry run pytest tests/test_demo_questions.py tests/test_output_format.py tests/test_semantic_router.py -q

# Token validation test
poetry run pytest tests/test_main_validation.py -q

# Check DB URL resolves
poetry run python -c "from talk_to_your_data_slackbot.data.database_url import resolve_database_url; print(resolve_database_url())"
```

---

## Related

| Doc | Purpose |
|-----|---------|
| [SLACK_SETUP.md](SLACK_SETUP.md) | Slack app creation, tokens, scopes |
| [ANALYST_QUESTIONS.md](ANALYST_QUESTIONS.md) | Question bank, table vs chart wording |
| [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md) | Component design and flows |
| [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) | Scope and conventions |

If you hit a new issue, add a row to the **Issue index** and a section with symptom → cause → fix → lesson so the next builder does not rediscover it.
