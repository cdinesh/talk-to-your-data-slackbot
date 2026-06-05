"""End-user demo questions from ANALYST_QUESTIONS.md must route and enrich reliably."""

from pathlib import Path

import pytest

from talk_to_your_data_slackbot.data.semantic import SemanticCatalog
from talk_to_your_data_slackbot.orchestration.router import route_question

SEMANTIC_DIR = Path(__file__).resolve().parents[1] / "semantic"

DEMO_QUESTIONS = [
    pytest.param(
        "How many users signed up by country?",
        "users",
        "users_by_country",
        "COUNT(user_id)",
        "table",
        id="users-by-country",
    ),
    pytest.param(
        "Show a bar chart of active subscriptions by plan",
        "subscriptions",
        "active_subscriptions_by_plan",
        "status = 'active'",
        "chart",
        id="active-subs-by-plan",
    ),
    pytest.param(
        "What is total revenue by payment method?",
        "payments",
        "revenue_by_payment_method",
        "GROUP BY method",
        "table",
        id="revenue-by-payment-method",
    ),
    pytest.param(
        "Plot revenue by plan",
        "payments",
        "revenue_by_plan",
        "JOIN subscriptions",
        "chart",
        id="revenue-by-plan",
    ),
    pytest.param(
        "How many sessions by activity type?",
        "sessions",
        "sessions_by_activity_type",
        "GROUP BY activity_type",
        "table",
        id="sessions-by-activity",
    ),
]


@pytest.fixture
def catalog() -> SemanticCatalog:
    return SemanticCatalog.from_directory(SEMANTIC_DIR)


@pytest.mark.parametrize(
    ("question", "expected_dataset", "golden_name", "sql_fragment", "output_format"),
    DEMO_QUESTIONS,
)
def test_demo_question_routes_and_enriches(
    catalog: SemanticCatalog,
    question: str,
    expected_dataset: str,
    golden_name: str,
    sql_fragment: str,
    output_format: str,
) -> None:
    result = route_question(question, catalog)

    assert result.clarification is None
    assert result.plan is not None
    assert result.plan.dataset_id == expected_dataset
    assert result.plan.output_format == output_format
    assert f"Primary dataset: {expected_dataset}" in result.plan.prompt
    assert "Analytics guidance" in result.plan.prompt
    assert "Reference SQL" in result.plan.prompt
    assert sql_fragment in result.plan.prompt
    if output_format == "table":
        assert "Response format: TABLE" in result.plan.prompt
    else:
        assert "Response format: CHART" in result.plan.prompt

    dataset = next(d for d in catalog.list_datasets() if d.id == expected_dataset)
    golden_names = {g.get("name") for g in dataset.golden_queries}
    assert golden_name in golden_names
