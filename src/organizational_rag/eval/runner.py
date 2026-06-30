"""Eval runner — loads golden cases, runs pipeline, scores results.

Usage:
    uv run python -m organizational_rag.eval.runner
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
from pathlib import Path

from organizational_rag.providers.llm.factory import create_llm_provider
from organizational_rag.repositories.kb_repository import KnowledgeBaseRepository
from organizational_rag.services.cleaner_service import CleanerService
from organizational_rag.services.enrichment_service import EnrichmentService
from organizational_rag.services.parser_service import ParserService
from .judges import SummaryJudge
from .metrics import score_case
from .models import EvalReport, EvalResult, GoldenCase

logger = logging.getLogger(__name__)

CASES_DIR = Path(__file__).parent / "cases"


def load_cases() -> list[GoldenCase]:
    """Load all .json golden cases from the cases/ directory."""
    cases: list[GoldenCase] = []
    for case_file in sorted(CASES_DIR.glob("*.json")):
        data = json.loads(case_file.read_text())
        cases.append(GoldenCase(**data))
    return cases


async def run_evals() -> EvalReport:
    """Run all golden cases through the enrichment pipeline and score results."""
    cases = load_cases()
    logger.info("Loaded %d eval cases", len(cases))

    # ---- Setup services ------------------------------------------------
    llm = create_llm_provider()
    parser = ParserService()
    cleaner = CleanerService()
    enrichment = EnrichmentService(llm)
    judger = SummaryJudge(llm)
    kb_repo = KnowledgeBaseRepository()

    results: list[EvalResult] = []

    for case in cases:
        logger.info("Evaluating %s…", case.document_id)
        result: EvalResult

        try:
            # Load document
            source = kb_repo.load_raw_document(case.document_id)
        except (FileNotFoundError, ValueError) as exc:
            results.append(await score_case(case, None, str(exc), None, None))
            continue

        try:
            # Parse → Clean → Enrich
            parsed = await parser.parse(source)
            cleaned = await cleaner.clean(parsed)
            enriched = await enrichment.enrich(cleaned, source.metadata)
        except Exception as exc:
            logger.exception("Pipeline failed for %s", case.document_id)
            results.append(await score_case(case, None, str(exc), None, None))
            continue

        # LLM-as-judge for summary quality
        try:
            score, reason = await judger.evaluate(enriched.parsed_text, enriched.summary)
        except Exception:
            score, reason = None, None

        result = await score_case(case, enriched, None, score, reason)
        results.append(result)

        # Per-case output
        status = "✅" if result.passed else "❌"
        logger.info(
            "%s %s | namespace=%s type=%s entity_f1=%.2f",
            status, case.document_id,
            result.namespace_correct, result.type_correct,
            result.entity_scores.f1,
        )

    # ---- Build report --------------------------------------------------
    passed = sum(1 for r in results if r.passed)
    failed = len(results) - passed
    namespace_acc = sum(1 for r in results if r.namespace_correct) / len(results) if results else 0
    type_acc = sum(1 for r in results if r.type_correct) / len(results) if results else 0
    avg_entity_f1 = sum(r.entity_scores.f1 for r in results) / len(results) if results else 0

    rel_f1s = [r.relationship_scores.f1 for r in results if r.relationship_scores is not None]
    avg_rel_f1 = sum(rel_f1s) / len(rel_f1s) if rel_f1s else None

    summary_scores = [r.summary_quality_score for r in results if r.summary_quality_score is not None]
    avg_summary = sum(summary_scores) / len(summary_scores) if summary_scores else None

    return EvalReport(
        total_cases=len(results),
        passed=passed,
        failed=failed,
        namespace_accuracy=round(namespace_acc, 4),
        type_accuracy=round(type_acc, 4),
        avg_entity_f1=round(avg_entity_f1, 4),
        avg_relationship_f1=round(avg_rel_f1, 4) if avg_rel_f1 is not None else None,
        avg_summary_quality=round(avg_summary, 4) if avg_summary is not None else None,
        per_case=results,
    )


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    report = asyncio.run(run_evals())
    print("\n" + "=" * 60)
    print("EVALUATION REPORT")
    print("=" * 60)
    print(f"Cases:      {report.passed}✅ / {report.failed}❌  (total {report.total_cases})")
    print(f"Namespace:  {report.namespace_accuracy:.1%}")
    print(f"Type:       {report.type_accuracy:.1%}")
    print(f"Entity F1:  {report.avg_entity_f1:.3f}")
    if report.avg_relationship_f1 is not None:
        print(f"Rel F1:     {report.avg_relationship_f1:.3f}")
    if report.avg_summary_quality is not None:
        print(f"Summary:    {report.avg_summary_quality:.3f}")
    print("-" * 60)
    for r in report.per_case:
        status = "✅" if r.passed else "❌"
        print(f"  {status} {r.document_id}")
        print(f"     namespace={r.namespace_correct} type={r.type_correct} "
              f"entity_f1={r.entity_scores.f1:.3f}", end="")
        if r.relationship_scores:
            print(f" rel_f1={r.relationship_scores.f1:.3f}", end="")
        if r.summary_quality_score:
            print(f" summary={r.summary_quality_score:.3f}", end="")
        print()
        if r.error:
            print(f"     ⚠️  {r.error}")
    print("=" * 60)

    sys.exit(1 if report.failed > 0 else 0)


if __name__ == "__main__":
    main()
