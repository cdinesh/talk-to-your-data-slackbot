# Analyst Question Bank — Talk-to-Your-Data Bot

Copy-paste these into Slack. Prefix every message with an `@mention` of the bot.

```
@Talk-to-Your-Data Bot <your question here>
```

The bot returns **tables** by default. Add words like **chart**, **bar chart**, **line chart**, **pie chart**, or **plot** to request a **chart** response when PandasAI can visualize the result.

---

## Guardrails (what is allowed)

| Rule | Detail |
|------|--------|
| Read-only | Only analytics questions — no writes or schema changes |
| Blocked phrases | `drop table`, `delete from`, `truncate`, `insert into`, `update ` |
| Channel | Use an invited channel with `@mention` (not DM in the current MVP) |
| Length | Keep questions under 2,000 characters |
| Routing | One dataset per question works best — be specific if the bot asks you to clarify |

### Examples that will be **blocked**

- `@Talk-to-Your-Data Bot delete from users where country = 'US'`
- `@Talk-to-Your-Data Bot drop table payments`
- `@Talk-to-Your-Data Bot update subscriptions set status = 'active'`

---

## Questions the bot cannot answer (but gives suggestions)

These pass guardrails but stop at **routing** or **policy** with a helpful reply under **Unable to answer** — not a data table or chart.

### Response type 1 — “I can answer questions about: payments, sessions, subscriptions, users.”

The question is too vague or off-topic: no keyword matches a dataset.

| Example question | Why it fails | What to ask instead |
|------------------|--------------|---------------------|
| What is the total? | No dataset named | `What is **total revenue**?` or `How many **users** do we have?` |
| Show me the numbers | Too vague | Name a metric: revenue, signups, sessions, subscriptions |
| Give me insights | Too vague | Ask a specific breakdown or trend |
| What happened last week? | No dataset keyword | `What was **revenue** last week?` or `How many **sessions** last week?` |
| Tell me about performance | Too vague | `Average **session duration** by country` |
| Summarize the data | Too vague | Pick one dataset and metric |
| What can you do? | Meta, not analytics | See supported datasets in the reply, then ask a concrete question |
| Help | Not a data question | Use examples from this doc |
| Hi there / Hello | Greeting only | Ask an analytics question |
| Build a dashboard | Out of scope | Ask for a **chart** or **table** in Slack instead |
| Export to Excel | Out of scope | Ask for a table result in-thread |
| Send me the raw database | Out of scope | Ask a specific read-only question |
| What tables exist? | Schema, not analytics | Ask about **users**, **payments**, **subscriptions**, or **sessions** |
| Run arbitrary SQL | Not supported as-is | Rephrase in plain English with a dataset name |
| Predict next year growth | Not in semantic model | Ask historical trends: `Chart **revenue** by month` |
| What is our NPS score? | Data not in catalog | Use available topics: users, subscriptions, payments, sessions |
| Show employee headcount | Dataset not available | `How many **users** signed up by country?` |
| Marketing campaign ROI | Dataset not available | `What is **total revenue** by payment method?` |

### Response type 2 — “Your question could match multiple datasets (…). Please be more specific.”

Two or more datasets tie on keyword score. Name the dataset you mean.

| Example question | Conflicting datasets | Rephrase |
|------------------|----------------------|----------|
| Compare subscriptions and payments | payments, subscriptions | Split into two questions, or ask one: `What is **total revenue**?` |
| How many by country and plan? | subscriptions, users | `How many **users** by country?` or `**Active subscriptions** by plan` |
| Average duration by country | sessions, users | `Average **session duration** by country` |
| Payments and sessions last month | payments, sessions | `**Revenue** last month` or `**Sessions** last month` |
| Show plan and revenue breakdown | payments, subscriptions | `**Revenue** by plan` or `**Active subscriptions** by plan` |
| Revenue and users by country | (may route to one; risky) | `**Users** by country` and `**Revenue** by country` separately |
| Users and subscriptions by plan | users, subscriptions | `**Subscriptions** by plan` or `**Users** by device type` |
| Active subscribers and payment volume | subscriptions, payments | `How many **active subscriptions**?` then `**Total revenue**?` |

### Response type 3 — Guardrail policy messages (not routing)

| Example question | Bot suggestion |
|------------------|----------------|
| *(empty @mention)* | Please ask a question about your data. |
| delete from users where country = 'US' | I can only run read-only analytics queries. |
| drop table payments | I can only run read-only analytics queries. |
| update subscriptions set status = 'active' | I can only run read-only analytics queries. |
| truncate sessions | I can only run read-only analytics queries. |
| *(question > 2,000 characters)* | Question is too long. Please shorten it. |
| *(wrong channel if `SLACK_ALLOWED_CHANNELS` is set)* | This channel is not enabled for the bot. |

### Advanced multi-table questions (now supported)

The bot registers **all four datasets** with PandasAI and passes **join hints** from the semantic YAML. These advanced questions work:

- `Plot quarterly revenue trends by region and subscription plan`
- `Show revenue by country and plan as a line chart`
- `Average session duration by country`

Trust line shows `Source: payments (+ joins)` (or the primary routed dataset).

### Not suggestions — routed but may still fail

These can **pass** routing and still return a generic error (`Something went wrong…`) if PandasAI or the DB cannot complete them:

- `Forecast next quarter revenue` (speculative, not historical aggregation)
- `What is churn?` (may or may not produce a useful answer)
- Chart requests when matplotlib/PandasAI errors

For those, check bot logs for `reasoning failed:`.

---

## Users (`public.users`)

Signup and acquisition: `country`, `device_type`, `signup_date`.

### Tables

- How many users signed up by country?
- How many users do we have in each country?
- What is the total user count?
- How many users signed up on each device type?
- Show users grouped by device type.
- How many users signed up from US vs EU vs India vs Rest?
- List the top countries by number of signups.
- What is the count of users per platform?
- How many mobile vs desktop vs tablet users signed up?
- Show a table of user counts by country and device type.

### Charts

- Show a **bar chart** of users signed up by country.
- **Plot** user signups by country.
- Create a **pie chart** of users by device type.
- **Visualize** signups by country as a bar chart.
- Draw a **line chart** of user signups over time by month.
- Show a **chart** of signup trends by `signup_date` month.
- **Plot** the distribution of users across countries.

### Time trends

- How many users signed up each month?
- Show monthly signup counts.
- What were signups by country in the last 90 days?
- **Chart** user signups over time (monthly).

---

## Subscriptions (`public.subscriptions`)

Plans, status, and lifecycle: `plan`, `status`, `start_date`, `end_date`.

### Tables

- How many subscriptions do we have in total?
- How many **active** subscriptions are there?
- How many active subscriptions by plan?
- Show active subscriptions grouped by plan.
- How many subscriptions are canceled vs expired vs active?
- What is the subscription count by status?
- How many subscriptions per plan (monthly, annual, free)?
- List subscription counts by plan and status.
- How many subscriptions started each month?
- Show subscriptions by start date month.

### Charts

- Show a **bar chart** of active subscriptions by plan.
- **Plot** subscription count by plan.
- Create a **pie chart** of subscriptions by status.
- **Visualize** active vs canceled vs expired subscriptions.
- Draw a **bar chart** of subscriptions by plan.
- **Chart** subscription starts over time by month.

### Country (subscriptions + users)

Be explicit — mention **subscriptions** so routing picks the right dataset:

- How many subscriptions by user country?
- Show total subscriptions grouped by country.
- **Bar chart** of subscriptions by country.

### Lifecycle & retention

- How many subscriptions have status `active`?
- How many canceled subscriptions do we have?
- How many expired subscriptions are there?
- Show active subscriptions for the monthly plan.
- How many annual plan subscriptions are active?

---

## Payments (`public.payments`)

Revenue and transactions: `amount_usd`, `method`, `payment_date`.

### Tables

- What is **total revenue**?
- What is the sum of all payment amounts in USD?
- How many payment transactions do we have?
- What is the **average payment amount**?
- Show total revenue by payment method.
- What is revenue by method (card, paypal, apple_pay, google_pay)?
- Show revenue by subscription plan for the **last 30 days**.
- What was revenue by plan in the past month?
- List total revenue grouped by payment method.
- What is the average transaction value?

### Charts

- Show a **bar chart** of total revenue by payment method.
- **Plot** revenue by payment method.
- Create a **pie chart** of revenue share by method.
- **Visualize** revenue by plan for the last 30 days as a bar chart.
- Draw a **line chart** of revenue over time by month.
- **Chart** monthly revenue trends.
- **Plot** daily revenue for the last 30 days.

### Time trends

- What was revenue each month?
- Show monthly total revenue.
- How much revenue did we make in the last 30 days?
- **Chart** revenue by `payment_date` month.

### Plan & revenue (payments + subscriptions)

Mention **revenue** or **payments** for routing:

- What is revenue by subscription plan?
- What is revenue by method and subscription plan?
- Show revenue by plan for the last 30 days.
- **Bar chart** of revenue by plan (last 30 days).
- **Plot** monthly revenue trends by payment method and subscription plan for the most recent year.

---

## Sessions (`public.sessions`)

Engagement: `duration_minutes`, `activity_type`, `session_date`.

### Tables

- How many sessions do we have in total?
- What is the **average session duration** in minutes?
- What is the total session duration across all sessions?
- How many sessions by activity type?
- Show session counts for browse, listen, and read.
- What is average session duration by country?
- List sessions grouped by activity type.
- Which activity type has the most sessions?
- What is the average duration for listen sessions?
- Show total sessions per activity type.

### Charts

- Show a **bar chart** of sessions by activity type.
- **Plot** session count by activity type.
- Create a **pie chart** of sessions by activity type (browse, listen, read).
- **Visualize** average session duration by country as a bar chart.
- Draw a **line chart** of session volume over time by month.
- **Chart** total sessions by month.
- **Plot** average session duration by country.

### Time trends

- How many sessions occurred each month?
- Show monthly session counts.
- **Chart** sessions over time by `session_date` month.
- What was average session duration by month?
### Engagement depth

- What is the average session length in minutes?
- Which country has the longest average sessions?
- Compare average session duration across countries.
- How many browse vs listen vs read sessions do we have?

---

## Quick reference — golden queries

These map directly to curated SQL in the semantic model. All are guardrail-safe.

| Dataset | Question |
|---------|----------|
| users | How many users signed up by country? |
| users | How many users signed up by device type? |
| subscriptions | How many active subscriptions by plan? |
| subscriptions | How many subscriptions by user country? |
| payments | What is total revenue by payment method? |
| payments | What is revenue by method and subscription plan? |
| payments | What is revenue by plan for the last 30 days? |
| payments | Plot monthly revenue trends by payment method and subscription plan for the most recent year |
| sessions | How many sessions by activity type? |
| sessions | What is average session duration by country? |

Add **“as a bar chart”** or **“plot this”** to any row above for a chart-style request.

---

## Chart wording cheat sheet

Use any of these phrases to nudge PandasAI toward a chart:

- `Show a bar chart of …`
- `Plot …`
- `Create a chart showing …`
- `Visualize …`
- `Draw a line chart of … over time`
- `Pie chart of …`
- `Chart … by month`

**Good chart candidates:** breakdowns by category (country, plan, method, activity type), comparisons across a small number of groups, and time series (monthly revenue, signups, sessions).

---

## Tips for reliable answers

1. **Name the topic** — include `users`, `revenue`, `subscriptions`, or `sessions` so the router picks one dataset.
2. **One question at a time** — avoid combining unrelated metrics in a single message.
3. **Ambiguous questions** — if the bot replies with “could match multiple datasets”, add the dataset name:
   - ❌ `How many by country?`
   - ✅ `How many **users** signed up by country?`
4. **Charts** — ask explicitly; the bot may still return a table if the result is not visualizable.
5. **Restart after config changes** — if you update `.env` or semantic YAML, restart `poetry run slackbot`.

---

## Suggested demo flow (5 questions)

Try these in order to exercise all four datasets:

1. `@Talk-to-Your-Data Bot How many users signed up by country?`
2. `@Talk-to-Your-Data Bot Show a bar chart of active subscriptions by plan`
3. `@Talk-to-Your-Data Bot What is total revenue by payment method?`
4. `@Talk-to-Your-Data Bot Plot revenue by plan `
5. `@Talk-to-Your-Data Bot How many sessions by activity type?`

---

## Related

- Semantic definitions: [`semantic/`](semantic/)
- Slack setup: [`SLACK_SETUP.md`](SLACK_SETUP.md)
- Troubleshooting (fixes & production lessons): [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md)
- Project scope: [`PROJECT_CONTEXT.md`](PROJECT_CONTEXT.md)
