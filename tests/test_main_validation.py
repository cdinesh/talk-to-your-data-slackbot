import pytest

from talk_to_your_data_slackbot.main import _validate_app_token


def test_validate_app_token_accepts_xapp(monkeypatch):
    monkeypatch.setenv("SLACK_APP_TOKEN", "xapp-1-test-token")
    assert _validate_app_token() == "xapp-1-test-token"


def test_validate_app_token_rejects_xoxb(monkeypatch):
    monkeypatch.setenv("SLACK_APP_TOKEN", "xoxb-bot-token")
    with pytest.raises(SystemExit):
        _validate_app_token()


def test_validate_app_token_rejects_missing(monkeypatch):
    monkeypatch.delenv("SLACK_APP_TOKEN", raising=False)
    with pytest.raises(SystemExit):
        _validate_app_token()
