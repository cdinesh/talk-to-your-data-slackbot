import pytest

from talk_to_your_data_slackbot.orchestration.output_format import detect_output_format


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("How many users signed up by country?", "table"),
        ("Show a table of user counts by country and device type", "table"),
        ("What is total revenue by payment method?", "table"),
        ("Show a bar chart of active subscriptions by plan", "chart"),
        ("Plot revenue by plan", "chart"),
        ("Visualize signups by country", "chart"),
        ("Draw a line chart of revenue over time", "chart"),
        ("Create a pie chart of users by device type", "chart"),
    ],
)
def test_detect_output_format(question: str, expected: str) -> None:
    assert detect_output_format(question) == expected
