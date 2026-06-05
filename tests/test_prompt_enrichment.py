from pathlib import Path

from talk_to_your_data_slackbot.data.semantic import SemanticCatalog
from talk_to_your_data_slackbot.orchestration.prompt_enrichment import enrich_analytics_prompt
from talk_to_your_data_slackbot.orchestration.router import route_question

SEMANTIC_DIR = Path(__file__).resolve().parents[1] / "semantic"


def test_enrich_quarterly_revenue_question():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    question = "Plot quarterly revenue trends by region and subscription plan"
    enriched = enrich_analytics_prompt(question, catalog, dataset_id="payments")

    assert enriched.startswith(question)
    assert "Primary dataset: payments" in enriched
    assert "Analytics guidance" in enriched
    assert "payments.subscription_id -> subscriptions.subscription_id" in enriched
    assert "users.country" in enriched or "u.country" in enriched
    assert "date_trunc('quarter'" in enriched
    assert "Response format: CHART" in enriched
    assert "quarter, region, and plan" in enriched


def test_enrich_sessions_by_activity_type():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    question = "How many sessions by activity type?"
    enriched = enrich_analytics_prompt(question, catalog, dataset_id="sessions")

    assert "Primary dataset: sessions" in enriched
    assert "sessions table only" in enriched
    assert "GROUP BY activity_type" in enriched
    assert "COUNT(session_id)" in enriched
    assert "Do not use payments" in enriched


def test_enrich_users_by_country():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    question = "How many users signed up by country?"
    enriched = enrich_analytics_prompt(question, catalog, dataset_id="users")

    assert "Primary dataset: users" in enriched
    assert "Response format: TABLE" in enriched
    assert "Do NOT call plt" in enriched
    assert "GROUP BY country" in enriched
    assert "COUNT(user_id)" in enriched


def test_enrich_table_users_by_country_and_device():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    question = "Show a table of user counts by country and device type"
    enriched = enrich_analytics_prompt(question, catalog, dataset_id="users")

    assert "Response format: TABLE" in enriched
    assert "device_type" in enriched
    assert "GROUP BY country, device_type" in enriched


def test_enrich_active_subscriptions_by_plan():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    question = "Show a bar chart of active subscriptions by plan"
    enriched = enrich_analytics_prompt(question, catalog, dataset_id="subscriptions")

    assert "Response format: CHART" in enriched
    assert "status = 'active'" in enriched
    assert "GROUP BY plan" in enriched


def test_enrich_monthly_revenue_by_payment_method_and_plan():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    question = (
        "Plot montly revenue trends by payment method and subcription plan "
        "for most recent year"
    )
    enriched = enrich_analytics_prompt(question, catalog, dataset_id="payments")

    assert "Primary dataset: payments" in enriched
    assert "Response format: CHART" in enriched
    assert "date_trunc('month'" in enriched
    assert "payment_method" in enriched or "p.method" in enriched
    assert "s.plan" in enriched or "GROUP BY 1, 2, 3" in enriched
    assert "latest_year" in enriched
    assert "Chart specification:" in enriched
    assert "LINE chart" in enriched
    assert "GROUP BY method" not in enriched or "date_trunc('month'" in enriched


def test_enrich_revenue_by_method_and_plan():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    question = "What is revenue by method and subscription plan?"
    enriched = enrich_analytics_prompt(question, catalog, dataset_id="payments")

    assert "Primary dataset: payments" in enriched
    assert "Response format: TABLE" in enriched
    assert "JOIN subscriptions" in enriched
    assert "GROUP BY p.method, s.plan" in enriched or "GROUP BY method and plan" in enriched
    assert "Do NOT aggregate away the plan dimension" in enriched
    assert "revenue_by_payment_method_and_plan" not in enriched  # SQL block, not name
    assert "GROUP BY method;" not in enriched


def test_enrich_revenue_by_payment_method():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    question = "What is total revenue by payment method?"
    enriched = enrich_analytics_prompt(question, catalog, dataset_id="payments")

    assert "GROUP BY method" in enriched
    assert "SUM(p.amount_usd)" in enriched or "SUM(amount_usd)" in enriched
    assert "GROUP BY p.method, s.plan" not in enriched


def test_enrich_revenue_by_plan():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    question = "Plot revenue by plan"
    enriched = enrich_analytics_prompt(question, catalog, dataset_id="payments")

    assert "JOIN subscriptions" in enriched
    assert "GROUP BY s.plan" in enriched or "GROUP BY plan" in enriched


def test_router_passes_enriched_prompt_for_quarterly_revenue():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    result = route_question(
        "Plot quarterly revenue trends by region and subscription plan.",
        catalog,
    )
    assert result.plan is not None
    assert "Analytics guidance" in result.plan.prompt
    assert "date_trunc('quarter'" in result.plan.prompt


def test_router_passes_enriched_prompt_for_sessions_activity():
    catalog = SemanticCatalog.from_directory(SEMANTIC_DIR)
    result = route_question("How many sessions by activity type?", catalog)
    assert result.plan is not None
    assert result.plan.dataset_id == "sessions"
    assert "Primary dataset: sessions" in result.plan.prompt
    assert "GROUP BY activity_type" in result.plan.prompt
