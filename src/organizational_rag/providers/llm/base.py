"""Abstract base class for LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel


class LLMProvider(ABC):
    """Strategy interface for LLM calls.

    Each provider wraps a LangChain chat model with the correct
    base_url for that provider. Structured output is handled by
    LangChain's .with_structured_output() — no manual fallback.
    """

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Model identifier used by this provider (matches prompt filename key)."""
        ...

    @abstractmethod
    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_model: type[BaseModel],
        *,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> BaseModel:
        """Generate structured output validated to a Pydantic model."""
        ...
