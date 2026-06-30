"""Data models for eval golden cases and results."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ExpectedEntities(BaseModel):
    person: list[str] = Field(default_factory=list)
    service: list[str] = Field(default_factory=list)
    project: list[str] = Field(default_factory=list)
    okr: list[str] = Field(default_factory=list)


class ExpectedRelationships(BaseModel):
    """Relationship as (source_label, source_name) → relation → (target_label, target_name)."""
    source_label: str
    source_name: str
    relation: str
    target_label: str
    target_name: str


class GoldenCase(BaseModel):
    """A single evaluation case — what the pipeline SHOULD produce."""
    document_id: str
    description: str = ""
    expected_namespace: str
    expected_type: str
    expected_entities: ExpectedEntities = Field(default_factory=ExpectedEntities)
    expected_relationships: list[ExpectedRelationships] = Field(default_factory=list)
    # Parsing quality ground truth (optional — sample extracted text)
    ground_truth_text_sample: str | None = None


class EntityScores(BaseModel):
    """Precision/recall for extracted entities."""
    precision: float
    recall: float
    f1: float
    expected_count: int
    extracted_count: int
    matched_count: int


class RelationshipScores(BaseModel):
    precision: float
    recall: float
    f1: float
    expected_count: int
    extracted_count: int
    matched_count: int


class EvalResult(BaseModel):
    """Result of evaluating a single golden case."""
    document_id: str
    passed: bool
    namespace_correct: bool
    type_correct: bool
    entity_scores: EntityScores
    relationship_scores: RelationshipScores | None  # None if HR (no graph)
    summary_quality_score: float | None  # 0-1, LLM-as-judge
    summary_quality_reason: str | None
    error: str | None = None


class EvalReport(BaseModel):
    """Aggregate across all cases."""
    total_cases: int
    passed: int
    failed: int
    namespace_accuracy: float
    type_accuracy: float
    avg_entity_f1: float
    avg_relationship_f1: float | None
    avg_summary_quality: float | None
    per_case: list[EvalResult]
