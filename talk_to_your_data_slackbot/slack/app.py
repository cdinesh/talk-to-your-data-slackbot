"""Slack Bolt application factory."""

from __future__ import annotations

import logging
import os

from slack_bolt import App

from talk_to_your_data_slackbot.slack.pipeline import process_mention

logger = logging.getLogger(__name__)


def create_app() -> App:
    """Create Slack Bolt app with signing secret and event handlers."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    app = App(
        token=os.environ["SLACK_BOT_TOKEN"],
        signing_secret=os.environ["SLACK_SIGNING_SECRET"],
    )

    @app.event("app_mention")
    def handle_mention(event, say, client):
        user = event.get("user", "?")
        channel = event.get("channel", "?")
        thread_ts = event.get("ts")
        logger.info("app_mention from user=%s channel=%s", user, channel)

        say(text="Working on your question…", thread_ts=thread_ts)

        try:
            reply = process_mention(event)
            say(text=reply.text, thread_ts=thread_ts)
            if reply.chart_path and os.path.isfile(reply.chart_path):
                try:
                    client.files_upload_v2(
                        channel=channel,
                        file=reply.chart_path,
                        thread_ts=thread_ts,
                        title="Chart",
                    )
                except Exception:
                    logger.exception("chart upload failed for channel=%s", channel)
            logger.info("delivered answer in channel=%s", channel)
        except Exception:
            logger.exception("pipeline failed for channel=%s", channel)
            say(
                text="*Unable to answer*\nSomething went wrong. Check bot logs and .env (OPENAI_API_KEY, DATABASE_URL).",
                thread_ts=thread_ts,
            )

    return app
