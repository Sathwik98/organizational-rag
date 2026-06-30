"""Graph repository — Neo4j data access.

Pure data access: Cypher queries, no business logic.
Uses sync Neo4j driver with asyncio.to_thread for Dramatiq thread-safety.
"""

from __future__ import annotations

import asyncio
from functools import partial

from neo4j import GraphDatabase

from organizational_rag.config import settings
from organizational_rag.domain.models.document import EnrichedDocument


# Shared sync driver — async driver breaks under asyncio.run() in threads
_neo4j_driver = GraphDatabase.driver(
    settings.neo4j_uri,
    auth=(settings.neo4j_user, settings.neo4j_password),
    max_connection_pool_size=50,
)


class GraphRepository:
    """Neo4j operations for document entities and relationships."""

    def __init__(self) -> None:
        self._driver = _neo4j_driver

    # ---- upsert ------------------------------------------------------------

    async def upsert_document_node(self, enriched: EnrichedDocument) -> None:
        """Create or update the Document node."""
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            partial(
                _run_query,
                self._driver,
                """
                MERGE (d:Document {document_id: $document_id})
                SET d.type = $type,
                    d.namespace = $namespace,
                    d.summary = $summary,
                    d.name = $name
                """,
                document_id=enriched.document_id,
                type=enriched.document_type,
                namespace=enriched.namespace,
                summary=enriched.summary,
                name=enriched.document_id,
            ),
        )

    async def upsert_entity(self, label: str, name: str, properties: dict | None = None) -> None:
        """Create or merge a graph node (Person, Project, Service, OKR)."""
        safe_label = _sanitize_label(label)
        props = properties or {}

        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            partial(
                _run_query,
                self._driver,
                f"MERGE (n:{safe_label} {{name: $name}}) SET n += $properties",
                name=name,
                properties=props,
            ),
        )

    async def upsert_relationship(
        self,
        source_label: str,
        source_name: str,
        relation: str,
        target_label: str,
        target_name: str,
        properties: dict | None = None,
    ) -> None:
        """Create or merge a relationship between two nodes."""
        safe_rel = _sanitize_relation(relation)
        safe_src = _sanitize_label(source_label)
        safe_tgt = _sanitize_label(target_label)
        props = properties or {}

        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            partial(
                _run_query,
                self._driver,
                f"""
                MATCH (src:{safe_src} {{name: $src_name}})
                MATCH (tgt:{safe_tgt} {{name: $tgt_name}})
                MERGE (src)-[r:{safe_rel}]->(tgt)
                SET r += $properties
                """,
                src_name=source_name,
                tgt_name=target_name,
                properties=props,
            ),
        )

    # ---- delete -------------------------------------------------------------

    async def delete_document(self, document_id: str) -> None:
        """Remove a Document node and its direct relationships (DETACH DELETE)."""
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            partial(
                _run_query,
                self._driver,
                "MATCH (d:Document {document_id: $document_id}) DETACH DELETE d",
                document_id=document_id,
            ),
        )

    async def rename_document(self, temp_id: str, final_id: str) -> None:
        """Update document_id on a Document node (for atomic swap)."""
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(
            None,
            partial(
                _run_query,
                self._driver,
                "MATCH (d:Document {document_id: $temp_id}) SET d.document_id = $final_id, d.name = $final_id",
                temp_id=temp_id,
                final_id=final_id,
            ),
        )

    async def get_service_alias_map(self) -> dict[str, str]:
        """Return {alias: canonical_name} for all seeded services."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _get_service_aliases, self._driver)

    async def get_person_alias_map(self) -> dict[str, str]:
        """Return {alias: canonical_name} for seeded persons."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, _get_person_aliases, self._driver)

    async def close(self) -> None:
        self._driver.close()


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _run_query(driver, query: str, **params) -> None:
    """Execute a write query on the sync Neo4j driver."""
    with driver.session() as session:
        session.run(query, **params)


def _get_service_aliases(driver) -> dict[str, str]:
    """Query all Service nodes and build alias→canonical map."""
    alias_map: dict[str, str] = {}
    with driver.session() as session:
        result = session.run("MATCH (s:Service) RETURN s.name AS name, s.aliases AS aliases")
        for record in result:
            name = record["name"]
            aliases = record["aliases"] or []
            alias_map[name] = name
            for alias in aliases:
                alias_map[alias] = name
    return alias_map


def _get_person_aliases(driver) -> dict[str, str]:
    """Query all Person nodes and build alias→canonical map.

    Includes explicit aliases from seed data and auto-adds unique first-name
    aliases (e.g. "minato" → "Minato Namikaze") to catch partial-name
    extractions without creating duplicate Person nodes.
    """
    people: list[tuple[str, list[str]]] = []
    with driver.session() as session:
        result = session.run("MATCH (p:Person) RETURN p.name AS name, p.aliases AS aliases")
        for record in result:
            people.append((record["name"], record["aliases"] or []))

    alias_map: dict[str, str] = {}
    first_name_counts: dict[str, int] = {}

    for name, aliases in people:
        alias_map[name] = name
        for alias in aliases:
            alias_map[alias] = name
        first_name = name.split()[0].strip().lower() if name.split() else ""
        if first_name:
            first_name_counts[first_name] = first_name_counts.get(first_name, 0) + 1

    for name, _aliases in people:
        first_name = name.split()[0].strip().lower() if name.split() else ""
        if first_name and first_name_counts.get(first_name) == 1 and first_name not in alias_map:
            alias_map[first_name] = name

    return alias_map


def _sanitize_label(label: str) -> str:
    return label.replace(" ", "_").replace("-", "_")


def _sanitize_relation(relation: str) -> str:
    return relation.replace(" ", "_").replace("-", "_").upper()
