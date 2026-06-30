"""Admin endpoints — seed organizational structure into the graph."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from organizational_rag.api.schemas.admin import BulkUpsertRequest, BulkUpsertResponse
from organizational_rag.api.schemas.common import ErrorResponse
from organizational_rag.repositories.graph_repository import GraphRepository
from organizational_rag.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["admin"])

_graph_repo = GraphRepository()
_admin_svc = AdminService(_graph_repo)


@router.post(
    "/entities",
    response_model=BulkUpsertResponse,
    responses={500: {"model": ErrorResponse}},
)
async def upsert_org_data(body: BulkUpsertRequest) -> BulkUpsertResponse:
    """Seed organizational structure into the graph.

    Upserts Person, Service, Project, OKR nodes and their relationships
    into Neo4j. Call this before document ingestion so entities can be
    matched against existing nodes.

    Example request:
    ```json
    {
      "entities": [
        {"label": "Person", "name": "Sathwik Kuriseti", "properties": {"email": "sathwik@r.com", "team": "payments"}},
        {"label": "Service", "name": "payment-service", "properties": {"team": "payments"}},
        {"label": "Person", "name": "Kailash", "properties": {"email": "kailash@r.com", "team": "payments"}}
      ],
      "relationships": [
        {"source_label": "Person", "source_name": "Sathwik Kuriseti", "relation": "REPORTS_TO", "target_label": "Person", "target_name": "Kailash"},
        {"source_label": "Person", "source_name": "Sathwik Kuriseti", "relation": "OWNS", "target_label": "Service", "target_name": "payment-service"}
      ]
    }
    ```
    """
    try:
        entities = [
            (e.label, e.name, e.properties)
            for e in body.entities
        ]
        relationships = [
            (r.source_label, r.source_name, r.relation, r.target_label, r.target_name, r.properties)
            for r in body.relationships
        ]

        n_entities = await _admin_svc.upsert_entities(entities)
        n_relationships = await _admin_svc.upsert_relationships(relationships)

        return BulkUpsertResponse(
            entities_upserted=n_entities,
            relationships_upserted=n_relationships,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
