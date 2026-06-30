"""LLM-as-judge for subjective eval metrics (summary quality, type appropriateness)."""

from __future__ import annotations

from langchain_core.messages import HumanMessage, SystemMessage

from organizational_rag.providers.llm.base import LLMProvider


SUMMARY_JUDGE_SYSTEM = """\
You are an expert evaluator of document summaries. Score how well a summary captures the key points of a document.

Output ONLY a JSON object:
{
  "score": 0.0-1.0,
  "reason": "brief explanation"
}

Scoring guide:
- 1.0: Perfect — captures all key points, concise, no hallucination
- 0.7-0.9: Good — misses minor details or slightly verbose
- 0.4-0.6: Okay — captures some points but misses important ones
- 0.0-0.3: Poor — largely irrelevant or hallucinated
"""

SUMMARY_JUDGE_USER = """\
Document excerpt (first 2000 chars):
{document_text}

Generated summary:
{summary}

Score the summary quality.
"""


class SummaryJudge:
    """Evaluates summary quality using an LLM."""

    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    async def evaluate(self, document_text: str, summary: str) -> tuple[float, str]:
        """Returns (score 0-1, reason)."""
        user = SUMMARY_JUDGE_USER.format(
            document_text=document_text[:2000],
            summary=summary,
        )
        response = await self._llm.generate_structured(
            system_prompt=SUMMARY_JUDGE_SYSTEM,
            user_prompt=user,
            output_model=_JudgeScore,
        )
        return response.score, response.reason


from pydantic import BaseModel, Field


class _JudgeScore(BaseModel):
    score: float = Field(ge=0.0, le=1.0)
    reason: str
