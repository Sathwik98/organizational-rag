"""Unit tests for EnrichmentResult.validate_namespace_entity_rules.

Tests are purely Pydantic — no LLM calls, no I/O.
Each test constructs an EnrichmentResult directly and asserts
the validator accepts or rejects it.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from organizational_rag.domain.models.enrichment import (
    EnrichmentResult,
    MetaDataOutput,
    OKREntry,
    PersonEntry,
    ProjectEntry,
    ServiceEntry,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_BASE = dict(
    summary="A summary.",
    summary_reason="Covers the key points.",
    type_reason="Matched document structure.",
)


def _result(namespace: str, type_: str, meta: MetaDataOutput) -> EnrichmentResult:
    return EnrichmentResult(
        **_BASE,
        type=type_,
        namespace=namespace,
        namespace_reason=f"Assigned {namespace} because of content.",
        meta_data=meta,
    )


def _meta(
    *,
    services: list[str] | None = None,
    projects: list[str] | None = None,
    persons: list[str] | None = None,
    okrs: list[str] | None = None,
) -> MetaDataOutput:
    return MetaDataOutput(
        service=[ServiceEntry(name=s, reason="extracted") for s in (services or [])],
        project=[ProjectEntry(name=p, reason="extracted") for p in (projects or [])],
        person=[PersonEntry(name=p, reason="extracted") for p in (persons or [])],
        okr=[OKREntry(name=o, reason="extracted") for o in (okrs or [])],
    )


# ---------------------------------------------------------------------------
# engineering namespace
# ---------------------------------------------------------------------------


class TestEngineeringNamespace:
    def test_service_only_is_valid(self):
        r = _result("engineering", "tech_spec", _meta(services=["payment-service"]))
        assert r.meta_data.service[0].name == "payment-service"

    def test_project_only_is_valid(self):
        r = _result("engineering", "runbook", _meta(projects=["project-alpha"]))
        assert r.meta_data.project[0].name == "project-alpha"

    def test_service_and_project_together_is_valid(self):
        r = _result(
            "engineering",
            "rca",
            _meta(services=["auth-service"], projects=["q3-infra"]),
        )
        assert len(r.meta_data.service) == 1
        assert len(r.meta_data.project) == 1

    def test_neither_service_nor_project_is_valid(self):
        """General engineering doc with no extracted entities."""
        r = _result("engineering", "meeting_notes", _meta())
        assert r.meta_data.service == []
        assert r.meta_data.project == []

    def test_multiple_services_is_valid(self):
        r = _result(
            "engineering",
            "api_doc",
            _meta(services=["auth-service", "token-service"]),
        )
        assert len(r.meta_data.service) == 2

    def test_persons_alongside_service_is_valid(self):
        r = _result(
            "engineering",
            "tech_spec",
            _meta(services=["checkout-service"], persons=["Alice"]),
        )
        assert len(r.meta_data.person) == 1


# ---------------------------------------------------------------------------
# product namespace
# ---------------------------------------------------------------------------


class TestProductNamespace:
    def test_project_only_is_valid(self):
        r = _result("product", "prd", _meta(projects=["checkout-v2"]))
        assert r.meta_data.project[0].name == "checkout-v2"

    def test_project_with_persons_is_valid(self):
        r = _result(
            "product",
            "prd",
            _meta(projects=["checkout-v2"], persons=["Bob"]),
        )
        assert r.meta_data.project[0].name == "checkout-v2"

    def test_project_with_okrs_is_valid(self):
        r = _result(
            "product",
            "project_plan",
            _meta(projects=["checkout-v2"], okrs=["Increase GMV by 20%"]),
        )
        assert len(r.meta_data.okr) == 1

    def test_service_in_prd_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            _result("product", "prd", _meta(projects=["checkout-v2"], services=["payment-service"]))
        assert "payment-service" in str(exc_info.value)
        assert "product documents must not contain service" in str(exc_info.value)

    def test_multiple_services_in_prd_all_named_in_error(self):
        with pytest.raises(ValidationError) as exc_info:
            _result(
                "product",
                "prd",
                _meta(projects=["checkout-v2"], services=["svc-a", "svc-b"]),
            )
        error_text = str(exc_info.value)
        assert "svc-a" in error_text
        assert "svc-b" in error_text

    def test_missing_project_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            _result("product", "prd", _meta())
        assert "product documents must have at least one project" in str(exc_info.value)

    def test_service_without_project_raises_both_errors(self):
        """Both violations (service present + project missing) should surface."""
        with pytest.raises(ValidationError):
            _result("product", "prd", _meta(services=["payment-service"]))


# ---------------------------------------------------------------------------
# hr namespace
# ---------------------------------------------------------------------------


class TestHRNamespace:
    def test_empty_entities_is_valid(self):
        r = _result("hr", "hr_policy", _meta())
        assert r.meta_data.service == []
        assert r.meta_data.project == []

    def test_persons_only_is_valid(self):
        """HR docs may mention persons (e.g. HR contact name)."""
        r = _result("hr", "hr_policy", _meta(persons=["HR Manager"]))
        assert r.meta_data.person[0].name == "HR Manager"

    def test_service_in_hr_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            _result("hr", "hr_policy", _meta(services=["payment-service"]))
        assert "hr documents must not contain service" in str(exc_info.value)

    def test_project_in_hr_raises(self):
        with pytest.raises(ValidationError) as exc_info:
            _result("hr", "hr_policy", _meta(projects=["q3-hiring"]))
        assert "hr documents must not contain project" in str(exc_info.value)

    def test_service_and_project_in_hr_raises(self):
        with pytest.raises(ValidationError):
            _result("hr", "holiday_calendar", _meta(services=["svc"], projects=["proj"]))
