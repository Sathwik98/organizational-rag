# Mock Team & Org Info for Graph DB Seeding — Acme Corp

---

## Persons

| person_id | name | email | role | team |
|-----------|------|-------|------|------|
| p001 | Naruto Uzumaki | naruto@acmecorp.com | Software Engineer | merchant-management-service |
| p002 | Sasuke Uchiha | sasuke@acmecorp.com | Tech Lead | onboarding |
| p003 | Ironman | ironman@acmecorp.com | Engineering Manager | onboarding |
| p004 | Minato Namikaze | minato@acmecorp.com | Engineering Manager | merchant-management-service |
| p005 | Sakura Haruno | sakura@acmecorp.com | Software Engineer | onboarding |
| p006 | Asta | asta@acmecorp.com | Software Engineer | payments |
| p007 | Yuno | yuno@acmecorp.com | Software Engineer | platform |
| p008 | Noelle Silva | noelle@acmecorp.com | Frontend Engineer | payments |
| p009 | Luck Voltia | luck@acmecorp.com | Software Engineer | merchant-management-service |
| p010 | Thor Odinson | thor@acmecorp.com | Product Manager | platform |
| p011 | Kakashi Hatake | kakashi@acmecorp.com | Software Engineer | onboarding |

---

## Reporting Structure (REPORTS_TO)

| person | reports_to | start_date | end_date |
|--------|-----------|------------|----------|
| p001 (Naruto) | p004 (Minato) | 2025-06-01 | null |
| p002 (Sasuke) | p003 (Ironman) | 2025-01-01 | null |
| p005 (Sakura) | p003 (Ironman) | 2025-01-01 | null |
| p006 (Asta) | p003 (Ironman) | 2025-01-01 | null |
| p007 (Yuno) | p004 (Minato) | 2025-01-01 | null |
| p008 (Noelle) | p003 (Ironman) | 2025-01-01 | null |
| p009 (Luck) | p004 (Minato) | 2025-01-01 | null |
| p011 (Kakashi) | p003 (Ironman) | 2025-01-01 | null |

---

## Services

| service_id | name | owner_email | team | namespace |
|------------|------|-------------|------|-----------|
| s001 | merchant-management-service | minato@acmecorp.com | merchant-management-service | tech |
| s002 | onboarding-service | ironman@acmecorp.com | onboarding | tech |
| s003 | business-verification-service | ironman@acmecorp.com | onboarding | tech |
| s004 | internal-tools | thor@acmecorp.com | platform | product |
| s005 | payments-service | asta@acmecorp.com | payments | tech |
| s006 | notification-service | yuno@acmecorp.com | platform | tech |
| s007 | risk-service | thor@acmecorp.com | platform | tech |
| s008 | auth-service | sasuke@acmecorp.com | platform | tech |
| s009 | dashboard-service | thor@acmecorp.com | platform | product |
| s010 | analytics-service | ironman@acmecorp.com | onboarding | tech |

---

## Projects

| project_id | name | status | okr_id | team |
|------------|------|--------|--------|------|
| proj001 | vpa-enablement | completed | okr001 | merchant-management-service |
| proj002 | mkyc-2.0 | completed | okr002 | onboarding |
| proj003 | ckyc-upload | completed | okr002 | onboarding |
| proj004 | mms-db-stability | in-progress | okr001 | merchant-management-service |
| proj005 | org-rag | in-progress | okr003 | platform |
| proj006 | payment-retry | completed | okr004 | payments |
| proj007 | notification-redesign | completed | okr003 | platform |
| proj008 | mms-attribute-filter | completed | okr001 | merchant-management-service |
| proj009 | kyc-auto-activation | in-progress | okr002 | onboarding |
| proj010 | merchant-risk-scoring | in-progress | okr004 | platform |
| proj011 | merchant-dashboard | in-progress | okr003 | platform |
| proj012 | cross-service-auth | in-progress | okr003 | platform |
| proj013 | settlement-reconciliation | completed | okr004 | payments |
| proj014 | onboarding-analytics | in-progress | okr002 | onboarding |
| proj015 | mms-db-sharding | planning | okr001 | merchant-management-service |
| proj016 | onboarding-stability | in-progress | okr002 | onboarding |

---

## OKRs

| okr_id | title | target | progress | status |
|--------|-------|--------|----------|--------|
| okr001 | Improve MMS reliability to 99.9% uptime | 99.9% uptime | 99.6% | in-progress |
| okr002 | Improve merchant onboarding MTU by 20% MoM | 11000 MTU | 11024 MTU | achieved |
| okr003 | Build internal tooling to reduce eng overhead by 30% | 30% reduction | 10% | in-progress |
| okr004 | Improve payment success rate to 97% | 97% | 94.5% | in-progress |

---

## Project → Service (INCLUDES)

| project | service |
|---------|---------|
| proj001 (vpa-enablement) | s001 (merchant-management-service) |
| proj002 (mkyc-2.0) | s002 (onboarding-service) |
| proj002 (mkyc-2.0) | s003 (business-verification-service) |
| proj003 (ckyc-upload) | s003 (business-verification-service) |
| proj004 (mms-db-stability) | s001 (merchant-management-service) |
| proj005 (org-rag) | s004 (internal-tools) |
| proj006 (payment-retry) | s005 (payments-service) |
| proj007 (notification-redesign) | s006 (notification-service) |
| proj008 (mms-attribute-filter) | s001 (merchant-management-service) |
| proj009 (kyc-auto-activation) | s003 (business-verification-service) |
| proj009 (kyc-auto-activation) | s002 (onboarding-service) |
| proj010 (merchant-risk-scoring) | s007 (risk-service) |
| proj011 (merchant-dashboard) | s009 (dashboard-service) |
| proj012 (cross-service-auth) | s008 (auth-service) |
| proj012 (cross-service-auth) | s001 (merchant-management-service) |
| proj012 (cross-service-auth) | s005 (payments-service) |
| proj012 (cross-service-auth) | s006 (notification-service) |
| proj013 (settlement-reconciliation) | s005 (payments-service) |
| proj014 (onboarding-analytics) | s010 (analytics-service) |
| proj015 (mms-db-sharding) | s001 (merchant-management-service) |
| proj016 (onboarding-stability) | s002 (onboarding-service) |

---

## Person → Project (WORKED_ON / LEADS)

| person | project | role |
|--------|---------|------|
| p001 (Naruto) | proj001 | WORKED_ON |
| p001 (Naruto) | proj002 | WORKED_ON |
| p001 (Naruto) | proj003 | WORKED_ON |
| p001 (Naruto) | proj004 | LEADS |
| p001 (Naruto) | proj008 | WORKED_ON |
| p001 (Naruto) | proj015 | WORKED_ON |
| p002 (Sasuke) | proj002 | LEADS |
| p002 (Sasuke) | proj003 | LEADS |
| p002 (Sasuke) | proj012 | LEADS |
| p003 (Ironman) | proj014 | LEADS |
| p005 (Sakura) | proj003 | WORKED_ON |
| p005 (Sakura) | proj016 | LEADS |
| p006 (Asta) | proj006 | LEADS |
| p006 (Asta) | proj013 | WORKED_ON |
| p007 (Yuno) | proj007 | LEADS |
| p007 (Yuno) | proj012 | WORKED_ON |
| p008 (Noelle) | proj002 | WORKED_ON |
| p008 (Noelle) | proj013 | LEADS |
| p009 (Luck) | proj002 | WORKED_ON |
| p009 (Luck) | proj015 | LEADS |
| p010 (Thor) | proj005 | LEADS |
| p010 (Thor) | proj010 | LEADS |
| p010 (Thor) | proj011 | LEADS |
| p011 (Kakashi) | proj002 | WORKED_ON |
| p011 (Kakashi) | proj009 | LEADS |

---

## Document → Project (BELONGS_TO) & Author

| document_id | filename | type | project_id | author_email |
|-------------|----------|------|------------|--------------|
| doc_001 | doc_001_vpa_tech_spec.docx | tech_spec | proj001 | naruto@acmecorp.com |
| doc_002 | doc_002_mms_rca.docx | rca | proj004 | naruto@acmecorp.com |
| doc_003 | doc_003_business_pan_tech_spec.docx | tech_spec | proj002 | naruto@acmecorp.com |
| doc_004 | doc_004_ckyc_upload_tech_spec.docx | tech_spec | proj003 | sasuke@acmecorp.com |
| doc_005 | doc_005_org_rag_prd.docx | prd | proj005 | thor@acmecorp.com |
| doc_006 | doc_006_payment_retry_tech_spec.docx | tech_spec | proj006 | asta@acmecorp.com |
| doc_007 | doc_007_payment_gateway_rca.docx | rca | proj006 | asta@acmecorp.com |
| doc_008 | doc_008_notification_service_tech_spec.docx | tech_spec | proj007 | yuno@acmecorp.com |
| doc_009 | doc_009_notification_service_rca.docx | rca | proj007 | yuno@acmecorp.com |
| doc_010 | doc_010_mms_attribute_filter_tech_spec.docx | tech_spec | proj008 | naruto@acmecorp.com |
| doc_011 | doc_011_mms_connection_pool_rca.docx | rca | proj004 | naruto@acmecorp.com |
| doc_012 | doc_012_merchant_risk_scoring_prd.docx | prd | proj010 | thor@acmecorp.com |
| doc_013 | doc_013_kyc_auto_activation_tech_spec.docx | tech_spec | proj009 | kakashi@acmecorp.com |
| doc_014 | doc_014_bvs_verification_rca.docx | rca | proj009 | kakashi@acmecorp.com |
| doc_015 | doc_015_merchant_dashboard_prd.docx | prd | proj011 | thor@acmecorp.com |
| doc_016 | doc_016_cross_service_auth_solution.docx | solution_doc | proj012 | sasuke@acmecorp.com |
| doc_017 | doc_017_settlement_reconciliation_tech_spec.docx | tech_spec | proj013 | noelle@acmecorp.com |
| doc_018 | doc_018_onboarding_analytics_prd.docx | prd | proj014 | ironman@acmecorp.com |
| doc_019 | doc_019_db_sharding_solution.docx | solution_doc | proj015 | luck@acmecorp.com |
| doc_020 | doc_020_onboarding_memory_leak_rca.docx | rca | proj016 | sakura@acmecorp.com |

---

## Sample Test Queries

### Graph DB Queries
1. What projects has Naruto worked on?
   → Person(naruto) → WORKED_ON → Projects (expect: proj001, proj002, proj003, proj004, proj008, proj015)

2. What services does Ironman's team own?
   → Person(ironman) ← REPORTS_TO ← Persons → WORKED_ON → Projects → INCLUDES → Services

3. What RCAs exist for merchant-management-service?
   → Service(mms) ← INCLUDES ← Projects ← BELONGS_TO ← Documents(type=rca) (expect: doc_002, doc_011)

4. Which projects are under OKR "Improve payment success rate"?
   → OKR(okr004) → HAS_PROJECT → Projects (expect: proj006, proj013)

5. Who authored the CKYC Upload tech spec?
   → Document(doc_004) → AUTHORED_BY → Person(Sasuke)

6. What did Minato's team work on?
   → Person(minato) ← REPORTS_TO ← Persons → WORKED_ON → Projects
   (expect: Naruto→proj001,proj002,proj003,proj004,proj008,proj015 | Yuno→proj007,proj012 | Luck→proj002,proj015)

### Hybrid Search + Reranker Stress Queries
7. Summarize all RCAs for MMS — should return doc_002 and doc_011 (both MMS, similar language)
8. What decisions were made about Kafka? — should match doc_004, doc_008, doc_009 (all mention Kafka)
9. What projects touch payments-service? — graph + vector hybrid query
10. What did Asta work on and what were the key decisions? — person + semantic query

