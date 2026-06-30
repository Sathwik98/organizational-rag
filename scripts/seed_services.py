"""Seed canonical services with ownership."""

import httpx
import json

BASE = "http://localhost:8000"

# Canonical services with aliases for fuzzy matching
services = [
    ("auth-service", ["auth-service"]),
    ("business-verification-service", ["BVS", "business-verification-service"]),
    ("merchant-management-service", ["MMS", "merchant-management-service"]),
    ("notification-service", ["notifications", "notification-service"]),
    ("ocr-provider", ["ocr-provider"]),
    ("onboarding-service", ["onboarding-service"]),
    ("payment-links", ["payment-links"]),
    ("payments-service", ["payments", "payments-gateway", "payments-service"]),
]

# Ownership: service → person
# ocr-provider intentionally has no owner
ownership = {
    "merchant-management-service": "Minato Namikaze",
    "onboarding-service": "Minato Namikaze",
    "auth-service": "Ironman",
    "business-verification-service": "Ironman",
    "notification-service": "Ironman",
    "payment-links": "Ironman",
    "payments-service": "Ironman",
}

# Build canonical name → aliases map
alias_map = {}
for canonical, aliases in services:
    for a in aliases:
        alias_map[a] = canonical

entities = [
    {"label": "Service", "name": canonical, "properties": {"aliases": aliases}}
    for canonical, aliases in services
]

relationships = []
for canonical, _ in services:
    if canonical in ownership:
        relationships.append({
            "source_label": "Service",
            "source_name": canonical,
            "relation": "OWNED_BY",
            "target_label": "Person",
            "target_name": ownership[canonical],
        })

resp = httpx.post(
    f"{BASE}/admin/entities",
    json={"entities": entities, "relationships": relationships},
    timeout=30,
)
print(f"Status: {resp.status_code}")
print(json.dumps(resp.json(), indent=2))
