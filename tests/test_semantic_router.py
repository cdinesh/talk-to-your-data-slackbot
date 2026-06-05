from pathlib import Path

from talk_to_your_data_slackbot.data.semantic import SemanticCatalog
from talk_to_your_data_slackbot.orchestration.router import route_question

SEMANTIC_DIR = Path(__file__).resolve().parents[1] / "semantic"


def test_catalog_loads_all_symantic_layer_datasets():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    ids = {d.id for d in catalog.list_datasets()}
    assert ids == {"users", "subscriptions", "payments", "sessions"}


def test_route_users_question():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    result = route_question("How many users signed up by country?", catalog)
    assert result.plan is not None
    assert result.plan.dataset_id == "users"
    assert result.plan.source == "public.users"


def test_route_payments_question():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    result = route_question("What is total revenue by payment method?", catalog)
    assert result.plan is not None
    assert result.plan.dataset_id == "payments"


def test_route_sessions_question():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    result = route_question("Average session duration by country", catalog)
    assert result.plan is not None
    assert result.plan.dataset_id == "sessions"


def test_route_subscriptions_question():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    result = route_question("How many active subscriptions by plan?", catalog)
    assert result.plan is not None
    assert result.plan.dataset_id == "subscriptions"


def test_route_quarterly_revenue_to_payments():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    result = route_question(
        "Plot quarterly revenue trends by region and subscription plan.",
        catalog,
    )
    assert result.plan is not None
    assert result.plan.dataset_id == "payments"
    assert result.plan.multi_table is True


def test_multi_table_question_avoids_ambiguous_clarification():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    result = route_question("Show plan and revenue breakdown", catalog)
    assert result.plan is not None
    assert result.clarification is None
