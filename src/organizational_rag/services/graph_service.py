"""Graph service — business logic over GraphRepository.

Handles orchestration of graph writes: upserting Document node,
entities, and relationships from enriched document output.
"""

from __future__ import annotations

from organizational_rag.domain.models.document import EnrichedDocument
from organizational_rag.repositories.graph_repository import GraphRepository


class GraphService:
    """Business logic for graph operations. Delegates data access to GraphRepository."""

    def __init__(self, repo: GraphRepository) -> None:
        self._repo = repo

    async def upsert_document(self, enriched: EnrichedDocument) -> None:
        """Upsert Document node + all entities and relationships."""
        # 1) Upsert Document node
        await self._repo.upsert_document_node(enriched)

        # 2) Upsert each entity (skip Document — already handled)
        for entity in enriched.entities:
            if entity.label == "Document":
                continue
            await self._repo.upsert_entity(entity.label, entity.name, entity.properties)

        # 3) Upsert each relationship
        for rel in enriched.relationships:
            await self._repo.upsert_relationship(
                source_label=rel.source_label,
                source_name=rel.source_name,
                relation=rel.relation,
                target_label=rel.target_label,
                target_name=rel.target_name,
                properties=rel.properties,
            )

    async def delete_by_document_id(self, document_id: str) -> None:
        """Remove a Document node and its relationships."""
        await self._repo.delete_document(document_id)

    async def swap_document(self, temp_document_id: str, final_document_id: str) -> None:
        """Atomic swap: delete final, rename temp to final."""
        await self._repo.delete_document(final_document_id)
        await self._repo.rename_document(temp_document_id, final_document_id)

    async def close(self) -> None:
        await self._repo.close()
