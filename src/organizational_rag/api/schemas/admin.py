"""Admin API schemas — entity and relationship upsert."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EntityLabel = Literal["Person", "Project", "Service", "OKR"]


class EntityUpsert(BaseModel):
    """Upsert a single graph entity (node)."""
    label: EntityLabel
    name: str
    properties: dict = Field(default_factory=dict)


class RelationshipUpsert(BaseModel):
    """Upsert a single graph relationship (edge)."""
    source_label: str
    source_name: str
    relation: str
    target_label: str
    target_name: str
    properties: dict = Field(default_factory=dict)


class BulkUpsertRequest(BaseModel):
    """Bulk upsert entities and relationships together."""
    entities: list[EntityUpsert] = Field(default_factory=list)
    relationships: list[RelationshipUpsert] = Field(default_factory=list)


class BulkUpsertResponse(BaseModel):
    """Result of a bulk upsert operation."""
    entities_upserted: int
    relationships_upserted: int
