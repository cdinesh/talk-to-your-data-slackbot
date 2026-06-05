from talk_to_your_data_slackbot.reasoning.pandasai_runner import _normalize_response


class _FakeResponse:
    def __init__(self, response_type, value):
        self.type = response_type
        self.value = value


def test_normalize_plot_response_as_chart():
    result = _normalize_response(_FakeResponse("plot", "exports/charts/temp_chart_test.png"))
    assert result.response_type == "chart"
    assert result.chart_path is not None
    assert result.chart_path.endswith("temp_chart_test.png")
