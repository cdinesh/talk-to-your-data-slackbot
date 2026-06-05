from talk_to_your_data_slackbot.intake.guardrails import GuardrailResult, check_guardrails
from talk_to_your_data_slackbot.intake.parser import ParsedQuestion


def test_guardrails_allow_valid_question():
    q = ParsedQuestion(text="signups by country", user_id="U1", channel_id="C1", thread_ts="1")
    decision = check_guardrails(q)
    assert decision.result == GuardrailResult.ALLOW


def test_guardrails_deny_write_intent():
    q = ParsedQuestion(text="delete from users", user_id="U1", channel_id="C1", thread_ts="1")
    decision = check_guardrails(q)
    assert decision.result == GuardrailResult.DENY
