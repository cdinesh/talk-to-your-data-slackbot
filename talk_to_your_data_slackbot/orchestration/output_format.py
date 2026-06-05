"""Detect whether the user wants a table or chart response."""

from __future__ import annotations

import re

_CHART_PATTERN = re.compile(
    r"(?i)\b("
    r"chart|plot|visuali[sz]e|graph|draw|"
    r"bar\s+chart|line\s+chart|pie\s+chart|"
    r"bar\s+graph|line\s+graph"
    r")\b"
)

_TABLE_PATTERN = re.compile(r"(?i)\btable\b")


def detect_output_format(question: str) -> str:
    """
    Return ``table`` or ``chart``.

    Per ANALYST_QUESTIONS.md: tables are the default. Charts require explicit
    chart/plot/visualize wording. An explicit ``table`` request always wins.
    """
    if _TABLE_PATTERN.search(question):
        return "table"
    if _CHART_PATTERN.search(question):
        return "chart"
    return "table"


def output_format_instructions(output_format: str) -> str:
    """Prompt block instructing PandasAI how to return results."""
    if output_format == "chart":
        return (
            "Response format: CHART (required).\n"
            "Create an appropriate visualization (bar, line, or pie chart).\n"
            "Save the chart to a file. Do NOT return only a raw dataframe."
        )
    return (
        "Response format: TABLE (required).\n"
        "Return the result as a pandas DataFrame only.\n"
        "Do NOT call plt.show(), plt.savefig(), plot(), or create any chart."
    )
