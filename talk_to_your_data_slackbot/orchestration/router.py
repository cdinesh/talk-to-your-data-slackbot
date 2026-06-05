"""Route questions to a registered dataset via the semantic model."""

from __future__ import annotations

from dataclasses import dataclass

from talk_to_your_data_slackbot.data.semantic import DatasetDefinition, SemanticCatalog
from talk_to_your_data_slackbot.orchestration.output_format import detect_output_format
from talk_to_your_data_slackbot.orchestration.prompt_enrichment import enrich_analytics_prompt

# Boost primary dataset when high-signal analytics terms appear in the question.
_TOPIC_BOOSTS: dict[str, tuple[str, ...]] = {
    "payments": (
        "revenue",
        "billing",
        "transaction",
        "amount",
        "payment",
    ),
    "users": (
        "signup",
        "signups",
        "acquisition",
        "device",
        "platform",
    ),
    "subscriptions": (
        "churn",
        "retention",
        "subscriber",
        "lifecycle",
        "active subscription",
    ),
    "sessions": (
        "session",
        "engagement",
        "duration",
        "activity type",
        "listen",
        "browse",
    ),
}


@dataclass
class DatasetPlan:
    dataset_id: str
    source: str
    prompt: str
    output_format: str = "table"  # "table" | "chart"
    multi_table: bool = True


@dataclass
class RouteResult:
    plan: DatasetPlan | None
    clarification: str | None = None


def _score_dataset(text: str, dataset: DatasetDefinition) -> int:
    lower = text.lower()
    score = sum(1 for kw in dataset.keywords if kw in lower)
    for topic, terms in _TOPIC_BOOSTS.items():
        if dataset.id != topic:
            continue
        score += sum(3 for term in terms if term in lower)
    return score


def _needs_multi_table(text: str, catalog: SemanticCatalog) -> bool:
    """True when the question spans multiple dataset topics (joins likely required)."""
    lower = text.lower()
    topics_hit = {
        dataset.id
        for dataset in catalog.list_datasets()
        if any(kw in lower for kw in dataset.keywords)
    }
    cross_table_signals = (
        "revenue" in lower and ("country" in lower or "region" in lower),
        "revenue" in lower and "plan" in lower,
        "session" in lower and ("country" in lower or "region" in lower),
        "subscription" in lower and ("country" in lower or "region" in lower),
        "quarterly" in lower and "revenue" in lower,
        "trend" in lower and "revenue" in lower,
    )
    return len(topics_hit) >= 2 or any(cross_table_signals)


def route_question(text: str, catalog: SemanticCatalog) -> RouteResult:
    """Keyword match with topic boosts; ties return clarification unless multi-table."""
    scored: list[tuple[int, DatasetDefinition]] = []
    for dataset in catalog.list_datasets():
        score = _score_dataset(text, dataset)
        if score > 0:
            scored.append((score, dataset))

    if not scored:
        supported = ", ".join(d.id for d in catalog.list_datasets())
        return RouteResult(
            plan=None,
            clarification=f"I can answer questions about: {supported}.",
        )

    scored.sort(key=lambda item: (-item[0], item[1].id))
    top_score = scored[0][0]
    top_matches = [dataset for score, dataset in scored if score == top_score]

    if len(top_matches) > 1 and not _needs_multi_table(text, catalog):
        names = ", ".join(d.id for d in top_matches)
        return RouteResult(
            plan=None,
            clarification=f"Your question could match multiple datasets ({names}). Please be more specific.",
        )

    primary = top_matches[0]
    if _needs_multi_table(text, catalog) and "revenue" in text.lower():
        revenue_match = next(
            (dataset for dataset in catalog.list_datasets() if dataset.id == "payments"),
            None,
        )
        if revenue_match is not None:
            primary = revenue_match

    output_format = detect_output_format(text)
    prompt = enrich_analytics_prompt(text, catalog, dataset_id=primary.id)

    return RouteResult(
        plan=DatasetPlan(
            dataset_id=primary.id,
            source=primary.source,
            prompt=prompt,
            output_format=output_format,
            multi_table=True,
        ),
    )
