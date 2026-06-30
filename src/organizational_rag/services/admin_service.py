"""Admin service — seed organizational structure into the graph.

Pre-populates Person, Service, Project, OKR nodes and their
relationships so that document ingestion can match against them.
"""

from __future__ import annotations

from organizational_rag.repositories.graph_repository import GraphRepository


class AdminService:
    """Business logic for admin/seed operations."""

    def __init__(self, repo: GraphRepository) -> None:
        self._repo = repo

    async def upsert_entities(
        self,
        entities: list[tuple[str, str, dict]],
    ) -> int:
        """Upsert multiple entities. Returns count processed."""
        for label, name, properties in entities:
            await self._repo.upsert_entity(label, name, properties)
        return len(entities)

    async def upsert_relationships(
        self,
        relationships: list[tuple[str, str, str, str, str, dict]],
    ) -> int:
        """Upsert multiple relationships. Returns count processed."""
        for src_label, src_name, rel, tgt_label, tgt_name, props in relationships:
            await self._repo.upsert_relationship(
                source_label=src_label,
                source_name=src_name,
                relation=rel,
                target_label=tgt_label,
                target_name=tgt_name,
                properties=props,
            )
        return len(relationships)
