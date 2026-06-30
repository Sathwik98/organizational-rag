"""Computes precision, recall, F1 for entities and relationships.

All matching is case-insensitive and whitespace-normalized.
"""

from __future__ import annotations

from organizational_rag.domain.models.document import EnrichedDocument
from .models import (
    EntityScores,
    EvalResult,
    GoldenCase,
    RelationshipScores,
)


def evaluate_entities(
    expected: list[str],
    extracted: list[str],
) -> EntityScores:
    """Compute precision/recall/F1 for named entities."""
    exp = {_normalize(e) for e in expected}
    ext = {_normalize(e) for e in extracted}
    matched = exp & ext

    precision = len(matched) / len(ext) if ext else 1.0
    recall = len(matched) / len(exp) if exp else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    return EntityScores(
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
        expected_count=len(exp),
        extracted_count=len(ext),
        matched_count=len(matched),
    )


def evaluate_relationships(
    expected: list[tuple[str, str, str, str, str]],  # (src_label, src_name, rel, tgt_label, tgt_name)
    extracted: list[tuple[str, str, str, str, str]],
) -> RelationshipScores:
    """Compute precision/recall/F1 for derived relationships."""
    exp = {(_normalize(a), _normalize(b), _normalize(c), _normalize(d), _normalize(e))
           for a, b, c, d, e in expected}
    ext = {(_normalize(a), _normalize(b), _normalize(c), _normalize(d), _normalize(e))
           for a, b, c, d, e in extracted}
    matched = exp & ext

    precision = len(matched) / len(ext) if ext else 1.0
    recall = len(matched) / len(exp) if exp else 1.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    return RelationshipScores(
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
        expected_count=len(exp),
        extracted_count=len(ext),
        matched_count=len(matched),
    )


def _normalize(text: str) -> str:
    return " ".join(text.lower().split())


def _rels_from_enriched(doc: EnrichedDocument) -> list[tuple[str, str, str, str, str]]:
    """Extract relationships as 5-tuples."""
    return [
        (r.source_label, r.source_name, r.relation, r.target_label, r.target_name)
        for r in doc.relationships
    ]


def _entities_from_enriched(doc: EnrichedDocument) -> list[str]:
    """Extract entity names from EnrichedDocument (excluding Document entity)."""
    return [e.name for e in doc.entities if e.label != "Document"]


async def score_case(
    case: GoldenCase,
    enriched: EnrichedDocument | None,
    error: str | None,
    summary_score: float | None,
    summary_reason: str | None,
) -> EvalResult:
    """Score a single eval case against pipeline output."""
    if error is not None or enriched is None:
        return EvalResult(
            document_id=case.document_id,
            passed=False,
            namespace_correct=False,
            type_correct=False,
            entity_scores=EntityScores(precision=0, recall=0, f1=0, expected_count=0, extracted_count=0, matched_count=0),
            relationship_scores=None,
            summary_quality_score=None,
            summary_quality_reason=None,
            error=error,
        )

    namespace_ok = enriched.namespace == case.expected_namespace
    type_ok = enriched.document_type == case.expected_type

    # Entity scores
    entity_names = _entities_from_enriched(enriched)
    entity_scores = _entity_scores_from_case(case, entity_names)

    # Relationship scores (None for HR since graph is skipped)
    rel_scores: RelationshipScores | None = None
    if enriched.namespace != "hr":
        expected_tuples = [
            (r.source_label, r.source_name, r.relation, r.target_label, r.target_name)
            for r in case.expected_relationships
        ]
        extracted_tuples = _rels_from_enriched(enriched)
        rel_scores = evaluate_relationships(expected_tuples, extracted_tuples)

    all_ok = namespace_ok and type_ok and entity_scores.f1 >= 0.5

    return EvalResult(
        document_id=case.document_id,
        passed=all_ok,
        namespace_correct=namespace_ok,
        type_correct=type_ok,
        entity_scores=entity_scores,
        relationship_scores=rel_scores,
        summary_quality_score=summary_score,
        summary_quality_reason=summary_reason,
        error=None,
    )


def _entity_scores_from_case(case: GoldenCase, entity_names: list[str]) -> EntityScores:
    all_expected = (
        case.expected_entities.person
        + case.expected_entities.service
        + case.expected_entities.project
        + case.expected_entities.okr
    )
    return evaluate_entities(all_expected, entity_names)
