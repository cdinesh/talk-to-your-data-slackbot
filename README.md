# Talk-to-Your-Data Slackbot

A Slack bot that answers natural-language questions about company data. It uses a governed semantic model (YAML), read-only PostgreSQL, and PandasAI to return **tables**, **text summaries**, or **charts** with trust metadata.

**Entry point:** `poetry run slackbot`

---

## Features

- **Slack Socket Mode** — no ngrok required for local development
- **Semantic routing** — keyword + golden-query enrichment over four datasets (`users`, `subscriptions`, `payments`, `sessions`)
- **Multi-table PandasAI agent** — joins across tables when questions require it
- **Read-only guardrails** — blocks write/destructive SQL intent before analytics run
- **Table or chart output** — tables by default; charts when you ask explicitly (`plot`, `bar chart`, etc.)
- **Trust metadata** — every answer shows source dataset, read-only note, and row count

---

## Example results (Slack)

Screenshots from a live bot session — tables by default, charts when requested explicitly.

### Table — single metric

**Question:** `What is total revenue?`

![Total revenue table](docs/examples/slack-total-revenue-table.png)

### Table — multi-dimension join

**Question:** `What is revenue by method and subscription plan?`

![Revenue by method and plan table](docs/examples/slack-revenue-by-method-and-plan-table.png)

### Chart — bar chart

**Question:** `Show a bar chart of total revenue by payment method.`

![Revenue bar chart](docs/examples/slack-revenue-bar-chart.png)

### Chart — pie chart

**Question:** `Create a pie chart of revenue share by method.`

![Revenue pie chart](docs/examples/slack-revenue-pie-chart.png)

### Chart — time series (multi-table)

**Question:** `Plot monthly revenue trends by payment method and subscription plan for the most recent year`

![Monthly revenue trends chart](docs/examples/slack-monthly-revenue-trends-chart.png)

More sample questions: [ANALYST_QUESTIONS.md](ANALYST_QUESTIONS.md)

---

## Tech stack

| Layer | Technology |
|-------|------------|
| Runtime | Python 3.10–3.11, Poetry |
| Slack | Slack Bolt, Socket Mode |
| Analytics | PandasAI v3, LiteLLM, OpenAI (`gpt-4o-mini` default) |
| Data | PostgreSQL (read-only), SQLAlchemy, psycopg2 |
| Semantic model | YAML in `semantic/` |
| Charts | Matplotlib (headless `Agg` backend) |

---

## Prerequisites

- **Python 3.10 or 3.11** (3.12+ is not supported — see `pyproject.toml`)
- **[Poetry](https://python-poetry.org/docs/#installation)** for dependency management
- **Slack workspace** where you can create an app ([setup guide](SLACK_SETUP.md))
- **PostgreSQL** database with read access (course Render DB or your own)
- **OpenAI API key** for PandasAI / LiteLLM

---

## Setup (clone to run)

**Quick reference** (after clone):

```bash
cd talk-to-your-data-slackbot
poetry env use python3.11
poetry config virtualenvs.in-project true --local
poetry install
cp .env.example .env          # edit with your keys
poetry run slackbot
```

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd talk-to-your-data-slackbot
```

### 2. Create a virtual environment

Use **Python 3.10 or 3.11** (3.12+ will not work with this project).

**Option A — Poetry manages the venv (recommended)**

```bash
# Point Poetry at a supported Python (adjust path if needed)
poetry env use python3.11

# Optional: create .venv inside this project folder
poetry config virtualenvs.in-project true --local
```

**Option B — Create `.venv` yourself, then use Poetry**

```bash
python3.11 -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows (PowerShell)
# .venv\Scripts\Activate.ps1

pip install poetry
```

Check the environment:

```bash
poetry env info
# or, if you activated .venv manually:
which python   # should point inside .venv
python --version   # 3.10.x or 3.11.x
```

### 3. Install dependencies

```bash
poetry install
```

This installs locked packages from `poetry.lock` into the virtual environment.

### 4. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` with your real values. **Required:**

| Variable | Description |
|----------|-------------|
| `SLACK_BOT_TOKEN` | Bot OAuth token (`xoxb-…`) |
| `SLACK_SIGNING_SECRET` | App signing secret |
| `SLACK_APP_TOKEN` | App-level token (`xapp-…`, scope `connections:write`) |
| `SLACK_SOCKET_MODE` | `true` (default) |
| `DATABASE_URL` or `DB_*` | Postgres connection |
| `OPENAI_API_KEY` | OpenAI API key |

Full Slack walkthrough: **[SLACK_SETUP.md](SLACK_SETUP.md)**

**Never commit `.env`** — it is gitignored.

### 5. Run the bot

**From the project folder** (with `.env` configured):

```bash
poetry run slackbot
```

Or activate the venv first, then run:

```bash
poetry shell
slackbot
```

Expected output:

```
Talk-to-Your-Data Slackbot starting (Socket Mode)…
```

Alternative entry point:

```bash
poetry run python -m talk_to_your_data_slackbot.main
```

If you created `.venv` manually (Option B) without `poetry shell`:

```bash
source .venv/bin/activate
poetry run slackbot
```

### 6. Verify in Slack

1. Invite the bot: `/invite @YourBotName`
2. Mention it with a question:

   ```
   @YourBotName How many users signed up by country?
   ```

3. You should see:
   - Immediate reply: `Working on your question…`
   - Follow-up: table or chart with `Source: users (+ joins) · read-only · N rows`

**Demo question flow:** see [ANALYST_QUESTIONS.md](ANALYST_QUESTIONS.md) (section “Suggested demo flow”).

### 7. Run tests (no live Slack/DB required)

```bash
poetry run pytest tests/ -q
```

Routing, guardrails, output-format, and prompt-enrichment tests run offline. Tests that import PandasAI may require a full Poetry environment on macOS.

---

## Architecture overview

![Architecture flow](docs/architecture-flow.png)

**Pipeline:** SlackUser → Intake → Router → Guardrails → PandasAI Agent → Formatter → Slack

**Data layer:** `semantic/*.yaml` + read-only Postgres

| Doc | Purpose |
|-----|---------|
| [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md) | Component design and flows |
| [docs/talk-to-your-data-architecture.excalidraw](docs/talk-to-your-data-architecture.excalidraw) | Editable multi-layer diagram |
| [TROUBLESHOOTING.md](TROUBLESHOOTING.md) | Past fixes and production lessons |

---

## Common issues

| Symptom | Fix |
|---------|-----|
| `invalid_auth` on startup | `SLACK_APP_TOKEN` must be `xapp-`, not `xoxb-`. See [SLACK_SETUP.md](SLACK_SETUP.md) |
| Bot silent on `@mention` | Keep `poetry run slackbot` running; check `app_mention` event subscription |
| Database connection failed | Check `DATABASE_URL` / `DB_*` in `.env`; see [TROUBLESHOOTING.md](TROUBLESHOOTING.md) §4 |
| Chart when you asked for table | Include the word **table**; default is table. See [ANALYST_QUESTIONS.md](ANALYST_QUESTIONS.md) |
| Wrong or varying charts | LLM non-determinism; golden-query enrichment helps. See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) §7–9 |

Full troubleshooting guide: **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)**

---

## Project structure

```
talk-to-your-data-slackbot/
├── pyproject.toml              # Dependencies and slackbot entry point
├── poetry.lock                 # Locked dependency versions (commit this)
├── .env.example                # Environment template (copy to .env)
├── .gitignore
├── README.md
├── SLACK_SETUP.md              # Slack app configuration
├── ANALYST_QUESTIONS.md        # Sample questions for demos
├── TROUBLESHOOTING.md          # Fixes and production lessons
├── SYSTEM_DESIGN.md
├── PROJECT_CONTEXT.md
├── AGENTS.md                   # Cursor development rules
├── semantic/                   # YAML semantic model (source of truth)
│   ├── users.yaml
│   ├── subscriptions.yaml
│   ├── payments.yaml
│   └── sessions.yaml
├── docs/
│   ├── architecture-flow.png
│   ├── examples/               # Slack screenshot examples (README)
│   └── talk-to-your-data-architecture.excalidraw
├── exports/charts/             # Runtime chart output (.gitkeep only in repo)
├── talk_to_your_data_slackbot/
│   ├── main.py                 # Entry point
│   ├── slack/                  # Bolt app + pipeline
│   ├── intake/                 # Parser + guardrails
│   ├── orchestration/          # Router, prompt enrichment, output format
│   ├── reasoning/              # PandasAI multi-table agent
│   ├── formatter/              # Slack response builder
│   ├── data/                   # database_url, semantic loader
│   └── supporting/             # Post-MVP: audit stub only
└── tests/
```

---

## Submission notes

- **Standalone repository** — clone only this folder; secrets live in local `.env` only
- **`poetry.lock` is committed** — ensures reproducible installs
- **Python `<3.12`** — required by current dependency pins
- **Post-MVP (not implemented):** Redis job queue, response cache, persistent audit log (`supporting/audit.py` is a stub)

### Push to GitHub

This folder is its own git repository (`main` branch). **Never commit `.env`** — it is gitignored.

**Option A — GitHub CLI** (creates the remote repo and pushes):

```bash
cd talk-to-your-data-slackbot
gh repo create talk-to-your-data-slackbot --public --source=. --remote=origin --push
```

**Option B — Create repo on GitHub manually**, then:

```bash
cd talk-to-your-data-slackbot
git remote add origin https://github.com/YOUR_USERNAME/talk-to-your-data-slackbot.git
git push -u origin main
```

**After making changes:**

```bash
git add -A
git status          # confirm .env is not listed
git commit -m "Describe your change"
git push
```

---

## Limitations

- Requires live **Postgres**, **Slack app**, and **OpenAI API** — not fully offline-testable end-to-end
- PandasAI generates code via LLM — answers can vary slightly between runs; golden-query enrichment improves consistency
- Synchronous pipeline in the Bolt handler (no background job queue in this submission)
- HTTP + ngrok fallback documented in [SLACK_SETUP.md](SLACK_SETUP.md) if Socket Mode is disabled

---

## Related documentation

- [SLACK_SETUP.md](SLACK_SETUP.md) — Slack app step-by-step
- [ANALYST_QUESTIONS.md](ANALYST_QUESTIONS.md) — question bank and demo flow
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — incident history and production checklist
- [SYSTEM_DESIGN.md](SYSTEM_DESIGN.md) — architecture detail
- [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) — scope and design rationale
