"""Nebius AI provider — uses LangChain with Nebius base_url."""

from __future__ import annotations

import httpx
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from organizational_rag.config import settings
from .base import LLMProvider


def _create_http_client() -> httpx.AsyncClient:
    """Create an httpx client (dev: skip SSL verify for Nebius custom cert)."""
    return httpx.AsyncClient(verify=False)


class NebiusProvider(LLMProvider):
    """LLM provider backed by Nebius Studio (OpenAI-compatible protocol)."""

    def __init__(self) -> None:
        self._llm = ChatOpenAI(
            model=settings.nebius_model,
            api_key=settings.nebius_api_key,
            base_url=settings.nebius_base_url,
            temperature=0,
            http_async_client=_create_http_client(),
        )

    @property
    def model_name(self) -> str:
        return settings.nebius_model

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        output_model: type[BaseModel],
        *,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> BaseModel:
        structured = self._llm.with_structured_output(output_model)
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
        return await structured.ainvoke(messages)
