"""PandasAI LLM configuration."""

from __future__ import annotations

import os

import pandasai as pai
from pandasai_litellm import LiteLLM


class LLMConfigurationError(Exception):
    """Raised when OPENAI_API_KEY is missing."""


def configure_llm() -> LiteLLM:
    """Register LiteLLM with PandasAI global config."""
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise LLMConfigurationError("OPENAI_API_KEY is required for analytics")
    model = os.getenv("PANDASAI_MODEL", "gpt-4o-mini")
    llm = LiteLLM(model=model, api_key=api_key)
    pai.config.set({"llm": llm})
    return llm
