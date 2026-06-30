"""Seed org structure — persons, services, and their relationships."""

import httpx
import json

BASE = "http://localhost:8000"

# ---------------------------------------------------------------------------
# Persons
# ---------------------------------------------------------------------------
persons = [
    ("p001", "Naruto Uzumaki", "naruto@acmecorp.com", "Software Engineer", "merchant-management-service", ["naruto"]),
    ("p002", "Sasuke Uchiha", "sasuke@acmecorp.com", "Tech Lead", "onboarding", ["sasuke"]),
    ("p003", "Ironman", "ironman@acmecorp.com", "Engineering Manager", "onboarding", ["ironman"]),
    ("p004", "Minato Namikaze", "minato@acmecorp.com", "Engineering Manager", "merchant-management-service", ["minato"]),
    ("p005", "Sakura Haruno", "sakura@acmecorp.com", "Software Engineer", "onboarding", ["sakura"]),
    ("p006", "Asta", "asta@acmecorp.com", "Software Engineer", "payments", ["asta"]),
    ("p007", "Yuno", "yuno@acmecorp.com", "Software Engineer", "platform", ["yuno"]),
    ("p008", "Noelle Silva", "noelle@acmecorp.com", "Frontend Engineer", "payments", ["noelle"]),
    ("p009", "Luck Voltia", "luck@acmecorp.com", "Software Engineer", "merchant-management-service", ["luck"]),
    ("p010", "Thor Odinson", "thor@acmecorp.com", "Product Manager", "platform", ["thor"]),
    ("p011", "Kakashi Hatake", "kakashi@acmecorp.com", "Software Engineer", "onboarding", ["kakashi"]),
    ("p012", "Fury", "fury@acmecorp.com", "Director", "engineering", ["fury"]),
]

reports_to = [
    ("Naruto Uzumaki", "Minato Namikaze"),
    ("Sasuke Uchiha", "Ironman"),
    ("Ironman", "Fury"),
    ("Minato Namikaze", "Fury"),
    ("Sakura Haruno", "Ironman"),
    ("Asta", "Ironman"),
    ("Yuno", "Minato Namikaze"),
    ("Noelle Silva", "Ironman"),
    ("Luck Voltia", "Minato Namikaze"),
    ("Kakashi Hatake", "Ironman"),
]

# ---------------------------------------------------------------------------
# Services (canonical — aliases used for fuzzy matching during enrichment)
# ---------------------------------------------------------------------------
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

service_ownership = {
    "merchant-management-service": "Minato Namikaze",
    "onboarding-service": "Minato Namikaze",
    "auth-service": "Ironman",
    "business-verification-service": "Ironman",
    "notification-service": "Ironman",
    "payment-links": "Ironman",
    "payments-service": "Ironman",
    # ocr-provider — intentionally no owner
}

# ---------------------------------------------------------------------------
# Build payload
# ---------------------------------------------------------------------------
entities = [
    {
        "label": "Person",
        "name": name,
        "properties": {"email": email, "role": role, "team": team, "aliases": aliases},
    }
    for _, name, email, role, team, aliases in persons
] + [
    {"label": "Service", "name": canonical, "properties": {"aliases": aliases}}
    for canonical, aliases in services
]

relationships = [
    {"source_label": "Person", "source_name": src, "relation": "REPORTS_TO",
     "target_label": "Person", "target_name": tgt}
    for src, tgt in reports_to
] + [
    {"source_label": "Service", "source_name": svc, "relation": "OWNED_BY",
     "target_label": "Person", "target_name": owner}
    for svc, owner in service_ownership.items()
]

resp = httpx.post(
    f"{BASE}/admin/entities",
    json={"entities": entities, "relationships": relationships},
    timeout=30,
)
print(f"Status: {resp.status_code}")
print(json.dumps(resp.json(), indent=2))
