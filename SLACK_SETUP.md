# Slack App Setup — Talk-to-Your-Data Bot

Step-by-step guide for configuring the Slack app and local environment used in this project. This setup uses **Socket Mode** so you can develop locally **without ngrok**.

---

## What you need

| Item | Purpose |
|------|---------|
| Slack workspace (admin or permission to install apps) | Where the bot runs |
| Python 3.10–3.11 + virtualenv + Poetry | Run the bot locally ([README](README.md) setup steps) |
| `.env` file | Slack tokens + database + OpenAI keys |

---

## Part 1 — Create the Slack app

1. Open [https://api.slack.com/apps](https://api.slack.com/apps).
2. Click **Create New App** → **From scratch**.
3. **App Name:** e.g. `Talk-to-Your-Data Bot`
4. **Pick a workspace** to develop in → **Create App**.

You land on the app’s **Basic Information** page. Keep this tab open.

---

## Part 2 — Enable Socket Mode

Socket Mode lets your local process receive events over a WebSocket instead of exposing a public HTTP URL.

1. In the left sidebar, open **Socket Mode**.
2. Toggle **Enable Socket Mode** to **ON**.
3. If prompted, confirm you understand Socket Mode is for apps that cannot expose a public endpoint.

> **Note:** With Socket Mode ON, you do **not** need a Request URL or ngrok for local development.

---

## Part 3 — Create an App-Level Token (`xapp-`)

Socket Mode requires a separate **App-Level Token** (not the bot token).

1. Go to **Basic Information** → scroll to **App-Level Tokens**.
2. Click **Generate Token and Scopes**.
3. **Token name:** e.g. `socket-mode`
4. **Scope:** add `connections:write`
5. Click **Generate** and copy the token. It starts with `xapp-`.
6. Save it — Slack shows the full value only once.

**Common mistake:** Do **not** put this token in `SLACK_BOT_TOKEN`. It belongs in `SLACK_APP_TOKEN`.

---

## Part 4 — Bot scopes (OAuth & Permissions)

The bot needs permission to read mentions and post replies.

1. Open **OAuth & Permissions** in the left sidebar.
2. Under **Scopes** → **Bot Token Scopes**, add:

| Scope | Why |
|-------|-----|
| `app_mentions:read` | Receive `@bot` mentions |
| `chat:write` | Post “Working on your question…” and answers |
| `files:write` | Upload chart images when a question returns a plot |

3. **If you use private channels** (lock icon on the channel name), also add:

| Scope | Why |
|-------|-----|
| `groups:history` | Read messages in private channels the bot is in |
| `groups:read` | Access private channel metadata |

4. Scroll up and click **Install to Workspace** (or **Reinstall to Workspace** if you already installed once).
5. Approve the permissions.
6. Copy **Bot User OAuth Token** — it starts with `xoxb-`. This is `SLACK_BOT_TOKEN`.

> **Important:** Reinstall the app whenever you add or remove scopes.

---

## Part 5 — Event Subscriptions

The bot only responds to `app_mention` events (an `@mention` in a channel).

1. Open **Event Subscriptions** in the left sidebar.
2. Toggle **Enable Events** to **ON**.
3. **Request URL:** leave empty when using Socket Mode (no ngrok needed).
4. Expand **Subscribe to bot events**.
5. Click **Add Bot User Event** and add:

```
app_mention
```

6. Click **Save Changes**.

---

## Part 6 — Copy the Signing Secret

Bolt validates incoming Slack payloads with the signing secret.

1. Go to **Basic Information** → **App Credentials**.
2. Copy **Signing Secret** (hex string).
3. This is `SLACK_SIGNING_SECRET` in `.env`.

---

## Part 7 — Configure `.env`

From the project root:

```bash
cd talk-to-your-data-slackbot
cp .env.example .env
```

Fill in the Slack section (no quotes, no trailing spaces):

```bash
# Slack
SLACK_BOT_TOKEN=xoxb-...          # OAuth & Permissions → Bot User OAuth Token
SLACK_SIGNING_SECRET=...          # Basic Information → Signing Secret
SLACK_APP_TOKEN=xapp-...          # Basic Information → App-Level Token (connections:write)
SLACK_SOCKET_MODE=true            # default — use Socket Mode locally

# Optional: restrict which channels the bot answers in (comma-separated channel IDs)
# SLACK_ALLOWED_CHANNELS=
```

### Token checklist

| `.env` variable | Prefix | Where to get it |
|-----------------|--------|-----------------|
| `SLACK_BOT_TOKEN` | `xoxb-` | OAuth & Permissions → Bot User OAuth Token |
| `SLACK_APP_TOKEN` | `xapp-` | Basic Information → App-Level Tokens (`connections:write`) |
| `SLACK_SIGNING_SECRET` | (hex) | Basic Information → Signing Secret |

### Related `.env` keys (not Slack, but required for real answers)

The bot connects to Slack with the tokens above. To return data tables (not just “Working on your question…”), also set:

```bash
# Postgres — either a full URL or separate DB_* vars
DATABASE_URL=postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}?sslmode=require
DB_USER=...
DB_PASS=...
DB_HOST=...
DB_PORT=5432
DB_NAME=...

# OpenAI (PandasAI)
OPENAI_API_KEY=sk-...
SEMANTIC_MODEL_PATH=./semantic
```

> If `DATABASE_URL` contains `{DB_USER}`-style placeholders, the app expands them from `DB_*` variables automatically.

Never commit `.env` to git.

---

## Part 8 — Install dependencies and start the bot

```bash
poetry install
poetry run slackbot
```

Expected startup line:

```
Talk-to-Your-Data Slackbot starting (Socket Mode)…
```

Leave this terminal running. When someone `@mentions` the bot, you should see:

```
INFO app_mention from user=U... channel=C...
```

---

## Part 9 — Invite the bot and test in Slack

### Invite to a channel

In the Slack channel where you want to test:

```
/invite @Talk-to-Your-Data Bot
```

(Use your app’s display name.)

### Ask a question

Use an **`@mention`** — plain text without `@bot` is ignored:

```
@Talk-to-Your-Data Bot How many users signed up by country?
```

### Expected behavior

1. **Immediate reply:** `Working on your question…`
2. **Follow-up reply (after a few seconds):** a table or text answer with timing and source metadata.

### What does *not* work (current MVP)

| Scenario | Result |
|----------|--------|
| Direct message (DM) to the bot | No handler — use a channel `@mention` instead |
| Message without `@mention` | Ignored |
| Bot shows **Inactive** in Slack | Normal for Socket Mode bots — does not mean the bot is down |

---

## Troubleshooting

### `invalid_auth` on startup (`apps.connections.open`)

Slack rejected `SLACK_APP_TOKEN`.

1. Confirm **Socket Mode** is **ON** (Part 2).
2. Confirm `SLACK_APP_TOKEN` starts with `xapp-` (not `xoxb-`).
3. Regenerate an App-Level Token with scope `connections:write`.
4. Update `.env` and restart: `poetry run slackbot`.

### Bot starts but never replies to `@mention`

1. Keep `poetry run slackbot` running.
2. Confirm **Event Subscriptions** → bot event `app_mention` is subscribed (Part 5).
3. Confirm scopes `app_mentions:read` and `chat:write` are installed (Part 4).
4. Run `/invite @YourBot` in the channel.
5. Use `@YourBot your question` — not a DM, not plain text.
6. For **private channels**, add `groups:history` and `groups:read`, then **reinstall** the app.

### “Sending messages to this app has been turned off”

You are likely messaging the bot in a **DM**. This MVP only handles **channel `@mentions`**. Post in a channel instead.

### Ack works but answer says “Unable to answer”

Slack is connected; the failure is downstream (database, OpenAI, or PandasAI). Check the terminal for `reasoning failed:` logs and verify `OPENAI_API_KEY` and `DB_*` / `DATABASE_URL` in `.env`.

### Tokens from the wrong workspace

`.env` tokens must come from the same Slack app installed on the workspace where your test channel lives.

---

## Optional — HTTP mode with ngrok (fallback)

Use this only if you cannot use Socket Mode.

1. In `.env`:

```bash
SLACK_SOCKET_MODE=false
PORT=3000
```

2. Start the bot: `poetry run slackbot`
3. In another terminal: `ngrok http 3000`
4. In Slack app → **Event Subscriptions** → set **Request URL** to:

```
https://<your-ngrok-host>/slack/events
```

Wait for **Verified**, then save.

---

## Quick reference — Slack app settings summary

| Slack app page | Setting | Value |
|----------------|---------|-------|
| Socket Mode | Enable Socket Mode | ON |
| Basic Information | App-Level Token | `connections:write` → `SLACK_APP_TOKEN` |
| Basic Information | Signing Secret | → `SLACK_SIGNING_SECRET` |
| OAuth & Permissions | Bot scopes | `app_mentions:read`, `chat:write` (+ `groups:*` for private channels) |
| OAuth & Permissions | Install app | Copy `xoxb-` → `SLACK_BOT_TOKEN` |
| Event Subscriptions | Enable Events | ON |
| Event Subscriptions | Bot events | `app_mention` |
| Local `.env` | `SLACK_SOCKET_MODE` | `true` |
| Terminal | Run command | `poetry run slackbot` |
| Slack channel | Invite + test | `/invite @Bot` then `@Bot your question` |

---

## Related docs

- [README.md](README.md) — project overview and short setup
- [.env.example](.env.example) — all environment variables
- [AGENTS.md](AGENTS.md) — development conventions
