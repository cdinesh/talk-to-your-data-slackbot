# Talk-to-Your-Data Slackbot — System Design

**Status:** MVP implemented (Slack + PandasAI + Postgres)  
**Diagram:** [docs/talk-to-your-data-architecture.excalidraw](docs/talk-to-your-data-architecture.excalidraw) (open in [Excalidraw](https://excalidraw.com))

---

## 1. Purpose

The **Talk-to-Your-Data Slackbot** is an in-Slack analytics agent. Team members `@mention` the bot with a natural-language question and receive a **table**, **text summary**, or **chart** backed by read-only company data.

**Primary users:** analysts, product managers, marketers who need fast answers without SQL or dashboards.

**Design principle:** **Fail closed** — when the system cannot answer safely, it returns a clear non-answer or clarification instead of guessing.

---

## 2. Goals and non-goals

### Goals

| Goal | Approach |
|------|----------|
| Natural-language access | PandasAI + governed semantic YAML |
| Trustworthy answers | Dataset citation, row count, elapsed time on every success |
| Safe production use | Read-only DB, guardrails before LLM/DB, no stack traces in Slack |
| Pleasant UX | Immediate ack, threaded replies, optional chart upload |
| Local development | Slack Socket Mode (no ngrok) |

### Non-goals (MVP)

- Write access to databases (`INSERT`, `UPDATE`, `DELETE`, DDL)
- Arbitrary cross-table joins **outside** semantic join hints and golden queries
- DM handler (channel `@mention` only today)
- Certified financial reporting / BI replacement
- Multi-tenant isolation beyond channel allowlists
- Background job queue (stubbed in `supporting/`; runs inline today)

---

## 3. Architecture overview

```mermaid
flowchart LR
  subgraph experience [Experience]
    SL[Slack Channel]
  end

  subgraph transport [Transport]
    SM[Socket Mode]
  end

  subgraph entry [Entry Point]
    MAIN[main.py + Bolt App]
  end

  subgraph service [Slackbot Service]
    INT[Intake\nparser + guardrails]
    ORCH[Orchestration\nrouter]
    SEM[Semantic YAML]
    REA[Reasoning\nPandasAI]
    FMT[Formatter]
    PIPE[pipeline.py]
  end

  subgraph data [Data Layer]
    PG[(PostgreSQL\nread-only)]
    YAML[semantic/*.yaml]
  end

  subgraph external [External]
    OAI[OpenAI API]
  end

  SL -->|app_mention| SM --> MAIN --> PIPE
  PIPE --> INT
  INT -->|allow| ORCH
  INT -->|deny| FMT
  ORCH --> SEM
  ORCH -->|clarify| FMT
  ORCH -->|plan| REA
  REA <--> PG
  REA --> OAI
  SEM --> YAML
  REA --> FMT
  FMT -->|text + chart| SL
```

Open the Excalidraw file for the full labeled diagram with layer colors and failure-path notes.

---

## 4. Components

### 4.1 Experience — Slack

| Item | Detail |
|------|--------|
| Trigger | `app_mention` in an invited channel |
| Transport | Socket Mode (`SLACK_APP_TOKEN`, `connections:write`) |
| Scopes | `app_mentions:read`, `chat:write`, `files:write` (charts) |
| UX | Ack → answer in thread; charts uploaded via `files_upload_v2` |

### 4.2 Entry — `main.py` + `slack/app.py`

- Validates `xapp-` app token; starts `SocketModeHandler`
- Registers Bolt handler for `app_mention`
- Posts immediate **“Working on your question…”** ack
- Delegates to `pipeline.process_mention()`

### 4.3 Intake — `intake/`

| Module | Responsibility |
|--------|----------------|
| `parser.py` | Strip `@mention`, build `ParsedQuestion` |
| `guardrails.py` | Empty text, length, channel allowlist, blocked SQL keywords |

**Blocked keywords:** `drop table`, `delete from`, `truncate`, `insert into`, `update `

### 4.4 Orchestration — `orchestration/router.py`

- Loads `SemanticCatalog` from `semantic/*.yaml`
- Keyword scoring routes question → single dataset (`users`, `subscriptions`, `payments`, `sessions`)
- **0 matches** → “I can answer questions about: …”
- **2+ ties** → “could match multiple datasets … be more specific”

### 4.5 Data — `data/`

| Module | Responsibility |
|--------|----------------|
| `semantic.py` | Load symantic-layer YAML (`table`, `fields`, `measures`, `golden_queries`) |
| `database_url.py` | Resolve `DATABASE_URL` / `DB_*` env vars |
| `database_url.py` | Resolve `DATABASE_URL` / `DB_*` placeholders for Postgres |

**Datasets (Postgres `public` schema):**

| ID | Table | Topics |
|----|-------|--------|
| `users` | `users` | signups, country, device |
| `subscriptions` | `subscriptions` | plans, status, lifecycle |
| `payments` | `payments` | revenue, methods, dates |
| `sessions` | `sessions` | duration, activity type |

### 4.6 Reasoning — `reasoning/`

| Module | Responsibility |
|--------|----------------|
| `llm.py` | LiteLLM + OpenAI (`PANDASAI_MODEL`) |
| `dataset_registry.py` | Register **all** semantic datasets with PandasAI (`pai.create` / `pai.load`) including join hints and golden-query examples |
| `pandasai_runner.py` | **Multi-table** `Agent(datasets).chat()`, normalize table/chart/text/error |
| `matplotlib_backend.py` | `MPLBACKEND=Agg` for headless charts in worker threads |

PandasAI receives users, subscriptions, payments, and sessions together so questions like *quarterly revenue by region and plan* can join across tables. Charts saved under `exports/charts/`; PNG uploaded to Slack thread.

### 4.7 Formatter — `formatter/slack_response.py`

Builds Analyst-style Slack messages:

- Header: **Table** / **Chart** / **Unable to answer**
- Body + elapsed seconds + trust line (`Source: users · read-only · N rows`)

### 4.8 Supporting — `supporting/` (stubs)

| Module | MVP | Production target |
|--------|-----|-------------------|
| `audit.py` | Structured log line | Persist `job_id`, user, dataset, latency |
| Queue / cache | Not wired | Redis async worker + response cache |

---

## 5. Request lifecycle

### Happy path

1. User: `@Talk-to-Your-Data Bot How many users signed up by country?`
2. Slack → Socket Mode → Bolt `app_mention`
3. Ack posted in thread
4. **Guardrails** → ALLOW
5. **Router** → `users` dataset
6. **PandasAI** queries `public.users` via Postgres; returns DataFrame
7. **Formatter** builds table reply
8. Second message posted in thread

### Failure paths (no PandasAI call)

| Stage | Condition | User sees |
|-------|-----------|-----------|
| Guardrails | Empty / blocked SQL / wrong channel | Policy message |
| Router | No keyword match | Supported dataset list |
| Router | Ambiguous match | “Be more specific” |

### Failure paths (after routing)

| Stage | Condition | User sees |
|-------|-----------|-----------|
| Reasoning | DB / OpenAI error | Sanitized hint (check logs for detail) |
| Chart | Matplotlib without Agg | Fixed via headless backend |

---

## 6. Technology stack

| Layer | Technology |
|-------|------------|
| Language | Python 3.10–3.11 |
| Packaging | Poetry |
| Slack | slack-bolt, Socket Mode |
| LLM | PandasAI 3 + LiteLLM → OpenAI |
| Database | PostgreSQL (SQLAlchemy, psycopg2) |
| Semantic model | YAML (symantic-layer format) |
| Charts | matplotlib (Agg backend) |
| Config | `.env` / python-dotenv |

---

## 7. Security and operations

| Control | Implementation |
|---------|------------------|
| DB access | Read-only credentials; no DML/DDL paths |
| Prompt safety | Keyword guardrails on user text |
| Secrets | `.env` only; never committed |
| Channel scope | Optional `SLACK_ALLOWED_CHANNELS` |
| Observability | `INFO` logs; `reasoning failed:` on errors; audit stub |
| Chart files | `exports/charts/` gitignored |

---

## 8. Configuration

| Variable | Purpose |
|----------|---------|
| `SLACK_BOT_TOKEN` | `xoxb-` bot OAuth token |
| `SLACK_APP_TOKEN` | `xapp-` Socket Mode token |
| `SLACK_SIGNING_SECRET` | Bolt request verification |
| `SLACK_SOCKET_MODE` | `true` (default) for local dev |
| `DATABASE_URL` / `DB_*` | Postgres connection |
| `OPENAI_API_KEY` | PandasAI reasoning |
| `SEMANTIC_MODEL_PATH` | Default `./semantic` |
| `MPLBACKEND` | `Agg` for charts |

See [SLACK_SETUP.md](SLACK_SETUP.md) and [.env.example](.env.example).

---

## 9. Testing and sample questions

- Unit tests: `tests/` (guardrails, router, semantic, matplotlib response types)
- Sample prompts: [ANALYST_QUESTIONS.md](ANALYST_QUESTIONS.md)
- Clarification examples: same doc, “Questions the bot cannot answer” section

---

## 10. Evolution (post-MVP)

1. **Async queue** — move PandasAI off Slack handler thread; keep sub-2s ack
2. **Audit persistence** — store every job outcome
3. **Response cache** — Redis TTL for repeated KPI questions
4. **DM handler** — `message.im` events
5. **Rich router** — embeddings or golden-query matching beyond keywords
6. **Multi-dataset plans** — explicit join rules in semantic YAML

---

## Related documents

| Document | Content |
|----------|---------|
| [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) | Scope summary for Cursor |
| [AGENTS.md](AGENTS.md) | Build order and conventions |
| [README.md](README.md) | Setup and troubleshooting |
| [docs/talk-to-your-data-architecture.excalidraw](docs/talk-to-your-data-architecture.excalidraw) | Visual architecture |
