"""Factory for LLM providers based on configuration."""

from __future__ import annotations

from organizational_rag.config import settings
from .base import LLMProvider
from .nebius import NebiusProvider
from .fireworks import FireworksProvider


def create_llm_provider() -> LLMProvider:
    """Return the configured LLM provider strategy."""
    provider_name = settings.enrichment_llm_provider

    if provider_name == "nebius":
        return NebiusProvider()
    if provider_name == "fireworks":
        return FireworksProvider()

    raise ValueError(f"Unknown LLM provider: {provider_name}")
