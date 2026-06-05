"""Build Analyst-style Slack responses."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SlackAnswer:
    header: str
    body: str
    elapsed_seconds: float
    trust_line: str
    chart_path: str | None = None


def format_answer(
    response_type: str,
    dataset_id: str,
    row_count: int | None,
    elapsed_seconds: float,
    chart_path: str | None = None,
) -> SlackAnswer:
    """Format a successful reasoning result for Slack."""
    header = "Chart" if response_type == "chart" else "Table"
    body = (
        "I've generated a chart for your question."
        if response_type == "chart"
        else "I've generated a table for your question."
    )
    rows = row_count if row_count is not None else "?"
    trust = f"Source: {dataset_id} (+ joins) · read-only · {rows} rows"
    return SlackAnswer(
        header=header,
        body=body,
        elapsed_seconds=elapsed_seconds,
        trust_line=trust,
        chart_path=chart_path,
    )


def format_non_answer(message: str) -> SlackAnswer:
    """Format a guardrail denial, clarification, or error."""
    return SlackAnswer(
        header="Unable to answer",
        body=message,
        elapsed_seconds=0.0,
        trust_line="",
    )
