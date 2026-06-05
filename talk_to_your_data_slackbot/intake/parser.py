"""Parse Slack events into a normalized question."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class ParsedQuestion:
    text: str
    user_id: str
    channel_id: str
    thread_ts: str


def parse_slack_mention(event: dict, bot_user_id: str | None = None) -> ParsedQuestion:
    """Strip bot mention and extract identifiers from a Slack app_mention event."""
    text = event.get("text", "")
    if bot_user_id:
        text = text.replace(f"<@{bot_user_id}>", "").strip()
    text = re.sub(r"<@[A-Z0-9]+>", "", text).strip()
    return ParsedQuestion(
        text=text,
        user_id=event.get("user", ""),
        channel_id=event.get("channel", ""),
        thread_ts=event.get("thread_ts") or event.get("ts", ""),
    )
