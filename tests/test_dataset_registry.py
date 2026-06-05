from talk_to_your_data_slackbot.data.semantic import SemanticCatalog
from talk_to_your_data_slackbot.reasoning.dataset_registry import _build_description

SEMANTIC_DIR = __import__("pathlib").Path(__file__).resolve().parents[1] / "semantic"


def test_build_description_includes_join_context():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    payments = next(d for d in catalog.list_datasets() if d.id == "payments")
    description = _build_description(payments)
    assert "subscription_id -> subscriptions.subscription_id" in description
    assert (
        "quarterly_revenue_by_country_and_plan" in description or "Quarterly revenue" in description
    )
