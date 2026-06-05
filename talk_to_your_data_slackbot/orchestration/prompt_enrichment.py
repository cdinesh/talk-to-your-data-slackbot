"""Enrich PandasAI prompts with join hints and golden-query SQL."""

from __future__ import annotations

import re
from dataclasses import dataclass

from talk_to_your_data_slackbot.data.semantic import DatasetDefinition, SemanticCatalog
from talk_to_your_data_slackbot.orchestration.output_format import (
    detect_output_format,
    output_format_instructions,
)

_USERS_BY_COUNTRY_AND_DEVICE = re.compile(
    r"(?i)"
    r"(?=.*\b(?:users?|signups?|signed\s+up)\b)"
    r"(?=.*\bcountry\b)"
    r"(?=.*\b(?:device\s*type|device|platform)\b)"
)

_USERS_BY_COUNTRY = re.compile(
    r"(?i)" r"(?=.*\b(?:users?|signups?|signed\s+up)\b)" r"(?=.*\bcountry\b)"
)

_ACTIVE_SUBSCRIPTIONS_BY_PLAN = re.compile(
    r"(?i)" r"(?=.*\bactive\b)" r"(?=.*\bsubscriptions?\b)" r"(?=.*\bplan\b)"
)

_MONTHLY_REVENUE_METHOD_AND_PLAN = re.compile(
    r"(?i)"
    r"(?=.*\b(?:revenue|billing)\b)"
    r"(?=.*\b(?:monthly|montly|mon\w*ly|trend(?:s)?)\b)"
    r"(?=.*\b(?:payment\s*method|method)\b)"
    r"(?=.*\b(?:subscr?iption|plan)\b)"
)

_REVENUE_BY_METHOD_AND_PLAN = re.compile(
    r"(?i)"
    r"(?=.*\b(?:revenue|billing)\b)"
    r"(?=.*\b(?:payment\s*method|method)\b)"
    r"(?=.*\b(?:subscr?iption|plan)\b)"
)

_REVENUE_BY_PAYMENT_METHOD = re.compile(
    r"(?i)"
    r"(?=.*\b(?:revenue|billing)\b)"
    r"(?=.*\b(?:payment\s*method|method)\b)"
    r"(?!.*\b(?:subscr?iption|plan)\b)"
)

_QUARTERLY_REVENUE_REGION_PLAN = re.compile(
    r"(?i)"
    r"(?=.*\b(?:quarter(?:ly)?|trend(?:s)?)\b)"
    r"(?=.*\b(?:revenue|billing|payment)\b)"
    r"(?=.*\b(?:region|country)\b)"
    r"(?=.*\b(?:plan|subscription)\b)"
)

_REVENUE_BY_PLAN = re.compile(r"(?i)" r"(?=.*\b(?:revenue|billing)\b)" r"(?=.*\bplan\b)")

_SESSIONS_BY_ACTIVITY = re.compile(r"(?i)" r"(?=.*\bsessions?\b)" r"(?=.*\bactivity(?:\s*type)?\b)")

_AVG_SESSION_DURATION_BY_COUNTRY = re.compile(
    r"(?i)"
    r"(?=.*\bsessions?\b)"
    r"(?=.*\b(?:duration|average|avg)\b)"
    r"(?=.*\b(?:country|region)\b)"
)

_GOLDEN_QUERY_HINTS: dict[str, dict[str, str]] = {
    "users_by_country_and_device_type": {
        "joins": "No joins required — query the users table only.",
        "notes": "Group by both country and device_type.",
        "aggregation": "SELECT country, device_type, COUNT(user_id) AS total_users GROUP BY country, device_type.",
    },
    "users_by_country": {
        "joins": "No joins required — query the users table only.",
        "notes": "Count signups using COUNT(user_id) grouped by country.",
        "aggregation": "GROUP BY country, COUNT(user_id) AS total_users.",
    },
    "active_subscriptions_by_plan": {
        "joins": "No joins required — query the subscriptions table only.",
        "notes": "Filter WHERE status = 'active' before grouping by plan.",
        "aggregation": "GROUP BY plan, COUNT(subscription_id) AS active_subscriptions WHERE status = 'active'.",
    },
    "monthly_revenue_by_payment_method_and_plan": {
        "joins": "payments.subscription_id -> subscriptions.subscription_id",
        "notes": (
            "Filter to the most recent calendar year present in payments "
            "(see latest_year CTE in reference SQL). "
            "Group by month, payment method, and subscription plan."
        ),
        "aggregation": (
            "date_trunc('month', payment_date), method, plan — "
            "SUM(amount_usd) per month, payment method, and plan."
        ),
        "visualization": (
            "Use a multi-series LINE chart. X-axis = month (YYYY-MM). "
            "Y-axis = total_revenue (USD). Draw one line per payment_method "
            "within each subscription plan (facet by plan or use distinct colors). "
            "Do not aggregate away method or plan dimensions."
        ),
    },
    "revenue_by_payment_method_and_plan": {
        "joins": "payments.subscription_id -> subscriptions.subscription_id",
        "notes": (
            "Return BOTH method and plan in the result. "
            "Do NOT aggregate away the plan dimension."
        ),
        "aggregation": (
            "JOIN subscriptions, GROUP BY method and plan, "
            "SUM(amount_usd) AS total_revenue — one row per (method, plan)."
        ),
    },
    "revenue_by_payment_method": {
        "joins": "No joins required — query the payments table only.",
        "notes": "Use the method column for payment method; sum amount_usd.",
        "aggregation": "GROUP BY method, SUM(amount_usd) AS total_revenue.",
    },
    "revenue_by_plan": {
        "joins": "payments.subscription_id -> subscriptions.subscription_id",
        "notes": "Use all payment history unless the question specifies a date range.",
        "aggregation": "JOIN subscriptions, GROUP BY plan, SUM(amount_usd) AS total_revenue.",
    },
    "quarterly_revenue_by_country_and_plan": {
        "joins": (
            "payments.subscription_id -> subscriptions.subscription_id\n"
            "subscriptions.user_id -> users.user_id"
        ),
        "notes": 'Map users.country to "region" when the question says region.',
        "aggregation": (
            "date_trunc('quarter', payment_date), country/region, plan — "
            "SUM(amount_usd) per quarter, region, and plan."
        ),
    },
    "sessions_by_activity_type": {
        "joins": "No joins required — query the sessions table only.",
        "notes": "Do not use payments, subscriptions, or revenue fields.",
        "aggregation": "GROUP BY activity_type, COUNT(session_id) AS total_sessions.",
    },
    "avg_session_duration_by_country": {
        "joins": "sessions.user_id -> users.user_id",
        "notes": "Use duration_minutes from sessions and country from users.",
        "aggregation": "GROUP BY users.country, AVG(duration_minutes).",
    },
}


@dataclass(frozen=True)
class _GoldenQueryRule:
    pattern: re.Pattern[str]
    dataset_id: str
    golden_query_name: str


_GOLDEN_QUERY_RULES: tuple[_GoldenQueryRule, ...] = (
    _GoldenQueryRule(
        _QUARTERLY_REVENUE_REGION_PLAN, "payments", "quarterly_revenue_by_country_and_plan"
    ),
    _GoldenQueryRule(
        _MONTHLY_REVENUE_METHOD_AND_PLAN,
        "payments",
        "monthly_revenue_by_payment_method_and_plan",
    ),
    _GoldenQueryRule(
        _REVENUE_BY_METHOD_AND_PLAN,
        "payments",
        "revenue_by_payment_method_and_plan",
    ),
    _GoldenQueryRule(_REVENUE_BY_PAYMENT_METHOD, "payments", "revenue_by_payment_method"),
    _GoldenQueryRule(_REVENUE_BY_PLAN, "payments", "revenue_by_plan"),
    _GoldenQueryRule(_USERS_BY_COUNTRY_AND_DEVICE, "users", "users_by_country_and_device_type"),
    _GoldenQueryRule(_USERS_BY_COUNTRY, "users", "users_by_country"),
    _GoldenQueryRule(
        _ACTIVE_SUBSCRIPTIONS_BY_PLAN, "subscriptions", "active_subscriptions_by_plan"
    ),
    _GoldenQueryRule(_SESSIONS_BY_ACTIVITY, "sessions", "sessions_by_activity_type"),
    _GoldenQueryRule(
        _AVG_SESSION_DURATION_BY_COUNTRY, "sessions", "avg_session_duration_by_country"
    ),
)


def _find_dataset(catalog: SemanticCatalog, dataset_id: str) -> DatasetDefinition | None:
    return next(
        (dataset for dataset in catalog.list_datasets() if dataset.id == dataset_id),
        None,
    )


def _find_golden_query(dataset: DatasetDefinition, name: str) -> dict | None:
    return next(
        (item for item in dataset.golden_queries if item.get("name") == name),
        None,
    )


def _match_golden_query_name(question: str, dataset_id: str) -> str | None:
    for rule in _GOLDEN_QUERY_RULES:
        if rule.dataset_id != dataset_id:
            continue
        if rule.pattern.search(question):
            return rule.golden_query_name
    return None


def _primary_dataset_block(dataset: DatasetDefinition) -> str:
    return (
        f"Primary dataset: {dataset.id} ({dataset.source}).\n"
        f"Start from this table; only join others if the question explicitly requires it.\n"
        f"Context: {dataset.description.strip() or dataset.id}"
    )


def _golden_query_block(golden_query_name: str, golden: dict, *, output_format: str) -> str:
    sql = (golden.get("sql") or "").strip()
    if not sql:
        return ""

    hints = _GOLDEN_QUERY_HINTS.get(golden_query_name, {})
    lines = [
        "Analytics guidance (follow this structure):",
        "",
        "Required joins:",
        hints.get("joins", "Use join hints from the semantic model."),
        "",
        hints.get("notes", ""),
        "",
        "Aggregation:",
        hints.get("aggregation", "Follow the reference SQL grouping."),
        "",
        "Reference SQL — use this aggregation before answering:",
        sql,
        "",
        "Output requirements:",
        output_format_instructions(output_format),
    ]
    if output_format == "chart":
        viz = hints.get("visualization", "").strip()
        if viz:
            lines.extend(["", "Chart specification:", viz])
    return "\n".join(line for line in lines if line)


def enrich_analytics_prompt(
    question: str,
    catalog: SemanticCatalog,
    *,
    dataset_id: str,
) -> str:
    """Append primary-dataset focus, output format, and golden-query SQL."""
    dataset = _find_dataset(catalog, dataset_id)
    if dataset is None:
        return question

    output_format = detect_output_format(question)
    parts = [
        question.strip(),
        "",
        output_format_instructions(output_format),
        "",
        _primary_dataset_block(dataset),
    ]

    golden_query_name = _match_golden_query_name(question, dataset_id)
    if golden_query_name:
        golden = _find_golden_query(dataset, golden_query_name)
        if golden:
            block = _golden_query_block(golden_query_name, golden, output_format=output_format)
            if block:
                parts.extend(["", block])

    return "\n".join(parts)
