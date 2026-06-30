"""Pydantic model for validated enrichment LLM output.

type is top-level (not inside meta_data). All entity lists are optional
— not every document has persons, services, projects, or OKRs.
Relationships are derived deterministically, not from the LLM.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


# ---------------------------------------------------------------------------
# Named entity with reasoning (all optional)
# ---------------------------------------------------------------------------


class PersonEntry(BaseModel):
    """A person extracted from the document."""
    name: str
    reason: str = Field(description="Why this person was extracted")


class ServiceEntry(BaseModel):
    """A service extracted from the document."""
    name: str
    reason: str = Field(description="Why this service was extracted")


class ProjectEntry(BaseModel):
    """A project extracted from the document."""
    name: str
    reason: str = Field(description="Why this project was extracted")


class OKREntry(BaseModel):
    """An OKR extracted from the document (if present)."""
    name: str
    reason: str = Field(description="Why this OKR was extracted")


# ---------------------------------------------------------------------------
# Metadata sub-object (entities only — ALL lists are optional)
# ---------------------------------------------------------------------------


class MetaDataOutput(BaseModel):
    """Entities grouped by category. All lists optional — HR docs won't have services, etc."""
    person: list[PersonEntry] = Field(default_factory=list)
    service: list[ServiceEntry] = Field(default_factory=list)
    project: list[ProjectEntry] = Field(default_factory=list)
    okr: list[OKREntry] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Top-level enrichment result
# ---------------------------------------------------------------------------


class EnrichmentResult(BaseModel):
    """Validated output of the enrichment LLM call."""

    summary: str = Field(description="2-4 sentence document-level summary")
    summary_reason: str = Field(description="What the summary focuses on and why")
    type: str = Field(description="Document type — tech_spec, rca, runbook, api_doc, prd, project_plan, hr_policy, etc.")
    type_reason: str = Field(description="Why this type was assigned")
    namespace: Literal["hr", "engineering", "product"] = Field(description="Domain namespace")
    namespace_reason: str = Field(description="Why this namespace was chosen")
    meta_data: MetaDataOutput = Field(default_factory=MetaDataOutput)

    @model_validator(mode="after")
    def validate_namespace_entity_rules(self) -> "EnrichmentResult":
        """Enforce namespace-scoped entity rules caught at parse time.

        - product: project required, service must be empty
        - hr: both service and project must be empty
        - engineering: no constraint (service expected, project optional)
        """
        ns = self.namespace
        svc = self.meta_data.service
        proj = self.meta_data.project

        if ns == "product":
            if svc:
                raise ValueError(
                    f"product documents must not contain service entities "
                    f"(found: {[s.name for s in svc]}). "
                    "Services belong in the tech spec, not the PRD."
                )
            if not proj:
                raise ValueError(
                    "product documents must have at least one project extracted."
                )

        elif ns == "hr":
            if svc:
                raise ValueError(
                    f"hr documents must not contain service entities (found: {[s.name for s in svc]})."
                )
            if proj:
                raise ValueError(
                    f"hr documents must not contain project entities (found: {[p.name for p in proj]})."
                )

        return self
