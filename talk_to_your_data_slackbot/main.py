"""Entry point — wire subsystems and start Slack Bolt app."""

from __future__ import annotations

import os
import sys

# Headless matplotlib before any dependency imports pyplot (Socket Mode runs off main thread).
os.environ.setdefault("MPLBACKEND", "Agg")

from dotenv import load_dotenv

load_dotenv()

_SOCKET_MODE_HINT = """
Socket Mode auth failed. Check your .env and Slack app settings:

  1. SLACK_APP_TOKEN must be an App-Level Token starting with xapp- (NOT xoxb- bot token)
  2. api.slack.com/apps → your app → Socket Mode → ON
  3. Basic Information → App-Level Tokens → generate with scope connections:write
  4. No quotes or trailing spaces in .env values
  5. Regenerate the app token if unsure, then restart: poetry run slackbot

Fallback (ngrok): set SLACK_SOCKET_MODE=false in .env
"""


def _socket_mode_enabled() -> bool:
    return os.getenv("SLACK_SOCKET_MODE", "true").lower() in ("1", "true", "yes")


def _validate_app_token() -> str:
    """Validate SLACK_APP_TOKEN before Socket Mode connect."""
    token = os.getenv("SLACK_APP_TOKEN", "").strip().strip('"').strip("'")
    if not token:
        print("Error: SLACK_APP_TOKEN is missing.", file=sys.stderr)
        print(_SOCKET_MODE_HINT, file=sys.stderr)
        raise SystemExit(1)
    if token.startswith("xoxb-"):
        print(
            "Error: SLACK_APP_TOKEN looks like a bot token (xoxb-).",
            file=sys.stderr,
        )
        print(
            "Use an App-Level Token (xapp-) from Basic Information → App-Level Tokens.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    if not token.startswith("xapp-"):
        print(
            f"Error: SLACK_APP_TOKEN must start with xapp- (got: {token[:8]}…).",
            file=sys.stderr,
        )
        print(_SOCKET_MODE_HINT, file=sys.stderr)
        raise SystemExit(1)
    return token


def run() -> None:
    """Start the Slackbot service (Socket Mode by default — no ngrok)."""
    from slack_bolt.adapter.socket_mode import SocketModeHandler
    from slack_sdk.errors import SlackApiError

    from talk_to_your_data_slackbot.slack.app import create_app

    app = create_app()

    if _socket_mode_enabled():
        app_token = _validate_app_token()
        print("Talk-to-Your-Data Slackbot starting (Socket Mode)…")
        try:
            handler = SocketModeHandler(app, app_token)
            handler.start()
        except SlackApiError as exc:
            if exc.response.get("error") == "invalid_auth":
                print("Error: Slack rejected SLACK_APP_TOKEN (invalid_auth).", file=sys.stderr)
                print(_SOCKET_MODE_HINT, file=sys.stderr)
                raise SystemExit(1) from exc
            raise
    else:
        port = int(os.getenv("PORT", "3000"))
        print(f"Talk-to-Your-Data Slackbot starting on port {port}…")
        app.start(port=port)


if __name__ == "__main__":
    run()
