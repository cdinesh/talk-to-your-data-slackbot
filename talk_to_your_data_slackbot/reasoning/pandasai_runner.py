"""PandasAI reasoning wrapper."""

from __future__ import annotations

import os
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
from pandasai import Agent

from talk_to_your_data_slackbot.data.semantic import SemanticCatalog
from talk_to_your_data_slackbot.reasoning.dataset_registry import register_all_datasets
from talk_to_your_data_slackbot.reasoning.llm import LLMConfigurationError, configure_llm
from talk_to_your_data_slackbot.reasoning.matplotlib_backend import configure_matplotlib_backend

_AGENT_CACHE: Agent | None = None


@dataclass
class ReasoningResult:
    response_type: str  # "table" | "chart" | "text" | "error"
    value: Any
    chart_path: str | None = None
    row_count: int | None = None
    error_detail: str | None = None


def _semantic_path() -> Path:
    return Path(os.getenv("SEMANTIC_MODEL_PATH", "./semantic"))


def _resolve_chart_path(path: str) -> str:
    """Return an absolute path to a chart file if it exists on disk."""
    candidate = Path(path)
    if candidate.is_file():
        return str(candidate.resolve())
    from_cwd = Path.cwd() / path
    if from_cwd.is_file():
        return str(from_cwd.resolve())
    return path


def _normalize_response(response: Any) -> ReasoningResult:
    response_type = getattr(response, "type", None)
    value = getattr(response, "value", response)

    if response_type == "error":
        return ReasoningResult(
            response_type="error",
            value=str(value),
            error_detail=str(value),
        )

    if response_type == "dataframe":
        if isinstance(value, pd.Series):
            frame = value.to_frame()
        elif isinstance(value, pd.DataFrame):
            frame = value
        else:
            return ReasoningResult(response_type="text", value=str(value))
        return ReasoningResult(
            response_type="table",
            value=frame.to_string(index=False),
            row_count=len(frame),
        )

    if response_type in ("chart", "plot"):
        chart_path = _resolve_chart_path(value if isinstance(value, str) else str(value))
        return ReasoningResult(
            response_type="chart",
            value="I've generated a chart for your question.",
            chart_path=chart_path,
        )

    if response_type in ("string", "number", None):
        return ReasoningResult(response_type="text", value=str(value))

    return ReasoningResult(response_type="text", value=str(value))


def build_multi_table_agent(*, refresh: bool = False) -> Agent:
    """Register all semantic datasets and return a multi-table PandasAI Agent."""
    global _AGENT_CACHE
    if _AGENT_CACHE is not None and not refresh:
        return _AGENT_CACHE

    configure_llm()
    catalog = SemanticCatalog.from_directory(_semantic_path())
    datasets = register_all_datasets(catalog)
    if not datasets:
        raise ValueError("No datasets registered for multi-table analytics")
    _AGENT_CACHE = Agent(datasets)
    return _AGENT_CACHE


def run_pandasai_chat(
    dataset_id: str,
    source: str,
    prompt: str,
    *,
    output_format: str = "table",
) -> ReasoningResult:
    """Execute PandasAI Agent.chat() with all registered datasets (multi-table)."""
    del source, output_format  # format guidance is embedded in prompt by router
    try:
        configure_matplotlib_backend()
        Path("exports/charts").mkdir(parents=True, exist_ok=True)
        agent = build_multi_table_agent()
        response = agent.chat(prompt)
        return _normalize_response(response)
    except LLMConfigurationError as exc:
        return ReasoningResult(
            response_type="error",
            value="Analytics is not configured. Set OPENAI_API_KEY in .env.",
            error_detail=str(exc),
        )
    except Exception as exc:
        return ReasoningResult(
            response_type="error",
            value="Something went wrong while running your question. Please try again.",
            error_detail=f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}",
        )
