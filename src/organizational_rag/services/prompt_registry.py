"""Prompt registry — loads system prompts from files keyed by model name.

Prompt files live in services/prompts/{model_name}.txt.
Falls back to prompts/default.txt when no model-specific file exists.
Prompt history is tracked via git — no version constants needed.

To add a model-specific prompt:
  Create services/prompts/{model_name}.txt
  (use the model name from settings, "/" replaced with "_")

Only consumed by the enrichment service.
"""

from __future__ import annotations

from pathlib import Path

from langchain_core.prompts import ChatPromptTemplate

_PROMPTS_DIR = Path(__file__).parent / "prompts"


def load_system_prompt(model_name: str) -> str:
    """Load the system prompt for the given model, falling back to default."""
    safe_name = model_name.replace("/", "_").replace(" ", "_")
    candidate = _PROMPTS_DIR / f"{safe_name}.txt"
    path = candidate if candidate.exists() else _PROMPTS_DIR / "default.txt"
    return path.read_text(encoding="utf-8").strip()


ENRICHMENT_USER_PROMPT_TEMPLATE = ChatPromptTemplate.from_messages([
    ("user", """\
Document metadata:
{metadata_json}

--- Document content ---
{document_text}
--- End document content ---

Extract the structured information as JSON with reasoning for every field.""")
])
