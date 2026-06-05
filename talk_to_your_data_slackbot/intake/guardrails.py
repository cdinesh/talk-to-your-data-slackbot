"""Guardrails — allowlists and safety checks before Engine execution."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from talk_to_your_data_slackbot.intake.parser import ParsedQuestion

BLOCKED_KEYWORDS = ("drop table", "delete from", "truncate", "insert into", "update ")


class GuardrailResult(Enum):
    ALLOW = "allow"
    DENY = "deny"


@dataclass
class GuardrailDecision:
    result: GuardrailResult
    reason: str | None = None


def check_guardrails(
    question: ParsedQuestion,
    allowed_channels: set[str] | None = None,
    max_length: int = 2000,
) -> GuardrailDecision:
    """Apply MVP guardrails. Fail closed on policy violations."""
    if not question.text.strip():
        return GuardrailDecision(GuardrailResult.DENY, "Please ask a question about your data.")
    if len(question.text) > max_length:
        return GuardrailDecision(GuardrailResult.DENY, "Question is too long. Please shorten it.")
    if allowed_channels and question.channel_id not in allowed_channels:
        return GuardrailDecision(GuardrailResult.DENY, "This channel is not enabled for the bot.")
    lower = question.text.lower()
    if any(kw in lower for kw in BLOCKED_KEYWORDS):
        return GuardrailDecision(
            GuardrailResult.DENY, "I can only run read-only analytics queries."
        )
    return GuardrailDecision(GuardrailResult.ALLOW)
