"""Enrichment service — type classification, namespace, summary, entity extraction.

Pipeline step 4: single LLM call → Pydantic model via LangChain structured output.
Relationships are DERIVED from metadata + extracted entities, not from the LLM.
LangChain is used for prompt management AND structured output — not for orchestration.
"""

from __future__ import annotations

import logging
from difflib import get_close_matches

import pydantic
from langchain_core.exceptions import OutputParserException

from organizational_rag.domain.models.document import (
    EnrichedDocument,
    Entity,
    ParsedDocument,
    Relationship,
)
from organizational_rag.domain.models.enrichment import EnrichmentResult
from organizational_rag.domain.models.metadata import DocumentMetadata
from organizational_rag.providers.llm.base import LLMProvider
from .prompt_registry import ENRICHMENT_USER_PROMPT_TEMPLATE, load_system_prompt


_log = logging.getLogger(__name__)

_MAX_ENRICHMENT_RETRIES = 2
_ENRICHMENT_VALIDATION_ERRORS = (pydantic.ValidationError, OutputParserException)


class EnrichmentService:
    """Classifies, summarizes, and extracts entities via LLM.

    Uses LangChain's .with_structured_output() → guaranteed valid
    EnrichmentResult Pydantic model. No manual JSON parsing.
    Retries up to _MAX_ENRICHMENT_RETRIES times on validation errors.
    """

    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    async def enrich(
        self,
        parsed: ParsedDocument,
        metadata: DocumentMetadata,
        *,
        service_aliases: dict[str, str] | None = None,
        person_aliases: dict[str, str] | None = None,
    ) -> EnrichedDocument:
        """Run enrichment → derive relationships → return EnrichedDocument."""

        system_prompt = load_system_prompt(self._llm.model_name)
        user_prompt = ENRICHMENT_USER_PROMPT_TEMPLATE.format(
            metadata_json=metadata.model_dump_json(indent=2),
            document_text=parsed.text,
        )

        result: EnrichmentResult | None = None
        for attempt in range(_MAX_ENRICHMENT_RETRIES + 1):
            try:
                result = await self._llm.generate_structured(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    output_model=EnrichmentResult,
                )
                break
            except _ENRICHMENT_VALIDATION_ERRORS as exc:
                if attempt < _MAX_ENRICHMENT_RETRIES:
                    _log.warning(
                        "Enrichment validation failed (attempt %d/%d) for %s: %s — retrying",
                        attempt + 1,
                        _MAX_ENRICHMENT_RETRIES + 1,
                        metadata.document_id,
                        exc,
                    )
                else:
                    _log.error(
                        "Enrichment validation failed after %d attempts for %s",
                        _MAX_ENRICHMENT_RETRIES + 1,
                        metadata.document_id,
                    )
                    raise

        assert result is not None  # guaranteed: loop raises on exhaustion

        # ---- Build entities from structured output ---------------------------
        # reason fields are used only for derivation-time filtering (_is_rejected_entity)
        # and are not stored in the graph — they are diagnostic, not query-relevant.
        # Normalize person names in-place first so entities + relationships agree.
        for person in result.meta_data.person:
            person.name = _normalize_person_name(person.name, person_aliases)

        entities: list[Entity] = []
        for p in result.meta_data.person:
            entities.append(Entity(label="Person", name=p.name, properties={"type": "person"}))
        for s in result.meta_data.service:
            canonical = _normalize_service_name(s.name, service_aliases)
            entities.append(Entity(label="Service", name=canonical, properties={"type": "service"}))
        for proj in result.meta_data.project:
            entities.append(Entity(label="Project", name=proj.name, properties={"type": "project"}))
        for okr in result.meta_data.okr:
            entities.append(Entity(label="OKR", name=okr.name, properties={"type": "okr"}))

        entities.append(Entity(
            label="Document",
            name=metadata.document_id,
            properties={
                "type": result.type,
                "namespace": result.namespace,
                "summary": result.summary,
            },
        ))

        # ---- Normalize service names in-place (both entities & relationships use same normalized names)
        for svc in result.meta_data.service:
            svc.name = _normalize_service_name(svc.name, service_aliases)

        # ---- Derive relationships (deterministic rules) ----------------------
        relationships = _derive_relationships(metadata, result)

        return EnrichedDocument(
            document_id=metadata.document_id,
            document_type=result.type,
            namespace=result.namespace,
            summary=result.summary,
            entities=entities,
            relationships=relationships,
            parsed_text=parsed.text,
            metadata=metadata,
        )


# ---------------------------------------------------------------------------
# Relationship derivation (deterministic rules)
# ---------------------------------------------------------------------------


def _derive_relationships(metadata: DocumentMetadata, result: EnrichmentResult) -> list[Relationship]:
    """Derive relationships from metadata.author + LLM-extracted entities.

    Uses LLM-extracted projects (not metadata), since metadata from
    Google Drive / Notion APIs doesn't include a project field.
    """
    rels: list[Relationship] = []
    doc_id = metadata.document_id

    # Pick the first LLM-extracted project and service as primaries
    primary_project = result.meta_data.project[0].name if result.meta_data.project else None
    primary_service = result.meta_data.service[0].name if result.meta_data.service else None

    # Author → AUTHORED → Document
    if metadata.author:
        rels.append(Relationship(
            source_label="Person", source_name=metadata.author,
            relation="AUTHORED",
            target_label="Document", target_name=doc_id,
        ))

    # Document → BELONGS_TO → Project (LLM-extracted)
    if primary_project:
        rels.append(Relationship(
            source_label="Document", source_name=doc_id,
            relation="BELONGS_TO",
            target_label="Project", target_name=primary_project,
        ))

    # Document → BELONGS_TO → OKR
    primary_okr = result.meta_data.okr[0].name if result.meta_data.okr else None
    if primary_okr:
        rels.append(Relationship(
            source_label="Document", source_name=doc_id,
            relation="BELONGS_TO",
            target_label="OKR", target_name=primary_okr,
        ))

    # Document → BELONGS_TO → Service (LLM-extracted, direct connection)
    if primary_service and not _is_rejected_entity(result.meta_data.service[0].reason):
        rels.append(Relationship(
            source_label="Document", source_name=doc_id,
            relation="BELONGS_TO",
            target_label="Service", target_name=primary_service,
        ))

    # LLM-extracted Persons → WORKED_ON → Project
    for person in result.meta_data.person:
        if primary_project:
            rels.append(Relationship(
                source_label="Person", source_name=person.name,
                relation="WORKED_ON",
                target_label="Project", target_name=primary_project,
            ))

    return rels


def _is_rejected_entity(reason: str) -> bool:
    """Check if entity was mentioned as rejected/alternative/out-of-scope."""
    rejection_keywords = ("rejected", "alternative", "not in scope", "out of scope", "not used")
    return any(kw in reason.lower() for kw in rejection_keywords)


# ---- Service name normalization (fuzzy matching) ---------------------------


def _normalize_service_name(name: str, alias_map: dict[str, str] | None = None) -> str:
    """Map an extracted service name to its canonical form.

    1) Strip '-service' suffix from both input and canonical names for comparison
    2) Exact alias match (case-insensitive)
    3) Fuzzy match fallback (80% cutoff)
    4) No match — hard fail, force explicit alias registration
    """
    if not alias_map:
        return name

    name_lower = name.lower()
    name_stripped = name_lower.removesuffix("-service").strip()

    # Build stripped alias map: stripped_name → canonical
    stripped_map: dict[str, str] = {}
    for alias, canonical in alias_map.items():
        stripped_map[alias.lower()] = canonical
        # Also add stripped version if it ends with -service
        stripped = alias.lower().removesuffix("-service").strip()
        if stripped and stripped != alias.lower():
            stripped_map[stripped] = canonical

    # 1) Exact match (try full name, then stripped)
    for key in (name_lower, name_stripped):
        if key in stripped_map:
            canonical = stripped_map[key]
            if name_lower != canonical.lower():
                _log.debug("Normalized service '%s' → '%s'", name, canonical)
            return canonical

    # 2) Fuzzy fallback
    candidates = list(stripped_map.keys())
    matches = get_close_matches(name_stripped, candidates, n=1, cutoff=0.8)
    if matches:
        canonical = stripped_map[matches[0]]
        _log.info("Fuzzy-matched service '%s' → '%s'", name, canonical)
        return canonical

    # 3) No match
    raise ValueError(
        f"Unmapped service '{name}' — add alias in seed_services.py and re-run seed"
    )


# ---- Person name normalization --------------------------------------------


def _normalize_person_name(name: str, alias_map: dict[str, str] | None = None) -> str:
    """Map extracted person names to canonical seeded names when possible.

    Strategy:
    1) Exact alias/full-name match (case-insensitive)
    2) Unique token match against alias/full-name tokens (e.g. "minato")
    3) Fuzzy fallback (90% cutoff)
    4) Otherwise keep the extracted name as-is

    We do not hard-fail on unknown people because documents may legitimately
    mention people who are not yet seeded.
    """
    if not alias_map:
        return name.strip()

    cleaned = name.strip()
    if not cleaned:
        return name

    cleaned_lower = cleaned.lower()

    normalized_map = {alias.lower(): canonical for alias, canonical in alias_map.items()}

    if cleaned_lower in normalized_map:
        canonical = normalized_map[cleaned_lower]
        if canonical != cleaned:
            _log.debug("Normalized person '%s' → '%s'", name, canonical)
        return canonical

    token_matches = {
        canonical
        for alias, canonical in normalized_map.items()
        if cleaned_lower in alias.split()
    }
    if len(token_matches) == 1:
        canonical = next(iter(token_matches))
        _log.info("Token-matched person '%s' → '%s'", name, canonical)
        return canonical

    canonical_names = sorted(set(normalized_map.values()))
    canonical_lookup = {canonical.lower(): canonical for canonical in canonical_names}
    fuzzy = get_close_matches(cleaned_lower, list(canonical_lookup.keys()), n=1, cutoff=0.9)
    if fuzzy:
        canonical = canonical_lookup[fuzzy[0]]
        _log.info("Fuzzy-matched person '%s' → '%s'", name, canonical)
        return canonical

    return cleaned

