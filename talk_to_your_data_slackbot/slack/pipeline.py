"""End-to-end mention processing: intake -> router -> reasoning -> formatter."""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from typing import Any

from talk_to_your_data_slackbot.data.semantic import SemanticCatalog
from talk_to_your_data_slackbot.formatter.slack_response import (
    SlackAnswer,
    format_answer,
    format_non_answer,
)
from talk_to_your_data_slackbot.intake.guardrails import GuardrailResult, check_guardrails
from talk_to_your_data_slackbot.intake.parser import parse_slack_mention
from talk_to_your_data_slackbot.orchestration.router import route_question
from talk_to_your_data_slackbot.reasoning.pandasai_runner import run_pandasai_chat

logger = logging.getLogger(__name__)


@dataclass
class MentionReply:
    text: str
    chart_path: str | None = None


def _allowed_channels() -> set[str] | None:
    raw = os.getenv("SLACK_ALLOWED_CHANNELS", "").strip()
    if not raw:
        return None
    return {c.strip() for c in raw.split(",") if c.strip()}


def _load_catalog() -> SemanticCatalog:
    path = os.getenv("SEMANTIC_MODEL_PATH", "./semantic")
    return SemanticCatalog.from_directory(path)


def _render_answer(answer: SlackAnswer, table_or_text: str | None = None) -> str:
    lines = [f"*{answer.header}*", answer.body]
    if answer.elapsed_seconds > 0:
        lines.append(f"Completed in {answer.elapsed_seconds:.1f}s")
    if answer.trust_line:
        lines.append(answer.trust_line)
    if table_or_text:
        lines.append(f"```\n{table_or_text}\n```")
    return "\n".join(lines)


def process_mention(event: dict[str, Any]) -> MentionReply:
    """Run the analytics pipeline and return Slack message text plus optional chart."""
    question = parse_slack_mention(event)
    logger.info(
        "processing question=%r dataset_path=%s", question.text, os.getenv("SEMANTIC_MODEL_PATH")
    )

    guard = check_guardrails(question, allowed_channels=_allowed_channels())
    if guard.result == GuardrailResult.DENY:
        return MentionReply(_render_answer(format_non_answer(guard.reason or "Request blocked.")))

    catalog = _load_catalog()
    route = route_question(question.text, catalog)

    if route.clarification:
        return MentionReply(_render_answer(format_non_answer(route.clarification)))

    assert route.plan is not None
    start = time.perf_counter()
    result = run_pandasai_chat(
        dataset_id=route.plan.dataset_id,
        source=route.plan.source,
        prompt=route.plan.prompt,
        output_format=route.plan.output_format,
    )
    elapsed = time.perf_counter() - start

    if result.response_type == "error":
        logger.error("reasoning failed: %s", result.error_detail)
        hint = str(result.value)
        if result.error_detail and "RateLimitError" in result.error_detail:
            hint = "OpenAI quota exceeded. Check billing or try again later."
        elif result.error_detail and "Database" in result.error_detail:
            hint = "Database connection failed. Check DB_* or DATABASE_URL in .env."
        return MentionReply(_render_answer(format_non_answer(hint)))

    if route.plan.output_format == "table" and result.response_type == "chart":
        logger.warning(
            "user requested table but PandasAI returned chart dataset=%s",
            route.plan.dataset_id,
        )
        return MentionReply(
            _render_answer(
                format_non_answer(
                    "You asked for a **table**, but a chart was generated. "
                    "Please try again — include the word **table** in your question."
                )
            )
        )

    if result.response_type == "chart":
        answer = format_answer(
            "chart", route.plan.dataset_id, result.row_count, elapsed, result.chart_path
        )
        return MentionReply(_render_answer(answer), chart_path=result.chart_path)

    if result.response_type == "table":
        answer = format_answer("table", route.plan.dataset_id, result.row_count, elapsed)
        return MentionReply(_render_answer(answer, str(result.value)))

    answer = format_answer("text", route.plan.dataset_id, None, elapsed)
    return MentionReply(_render_answer(answer, str(result.value)))
