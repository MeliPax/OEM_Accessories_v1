# 09 — Documentation Map

**Status:** Draft, for review
**Updated:** 2026-12-23
**Summary:** The full set of documents v3 needs, who each one is for, where it lives, and its status. The design documents and this semantics set exist. The rest are planned, to be written when the part of the system they describe is built.

Status: **Exists** · **Planned** (write when the system part is built) · **Later** (after first production use)

## 1. Understand the system

| Document | For | Purpose | Location | Status | When |
|---|---|---|---|---|---|
| v3 README | everyone | What v3 is, doc index | `v3/README.md` | Exists | — |
| Architecture | engineers | Layers, pipelines, engine, platform | `v3/planning/01_ARCHITECTURE.md` | Exists | — |
| Vocabulary layer | engineers, data stewards | Shared normalization | `v3/planning/02_VOCABULARY_LAYER.md` | Exists | — |
| Source layout inventory | engineers | How OEM files look | `v3/planning/03_SOURCE_LAYOUT_INVENTORY.md` | Exists | refresh per new OEM template |
| Decisions | everyone | Decision log, open questions | `v3/planning/04_DECISIONS.md` | Exists | ongoing |
| Metadata | engineers, ops | What is captured where | `v3/planning/05_METADATA.md` | Exists | — |
| Semantics set (this folder) | everyone | Definitions, ontology, dictionary, rules, codes | `v3/semantics/` | Exists | ongoing |
| Diagrams | everyone | Figures for the key concepts | `v3/planning/diagrams/` | Planned | next |
| Architecture decision records (ADRs) | engineers | One file per significant decision, with context, options and consequences. Grows out of `04_DECISIONS.md` once decisions need more than a table row | `v3/adr/NNNN-title.md` | Planned | with the build |

## 2. Build and change it

| Document | For | Purpose | Location | Status | When |
|---|---|---|---|---|---|
| Developer guide | engineers | Set up, run locally, project layout, coding conventions, how to add a step | `v3/docs/DEVELOPER_GUIDE.md` | Planned | engine phase |
| Step library reference | engineers | Every step: parameters, behaviour, metrics, examples (generated from step docstrings) | `v3/docs/steps/` | Planned | engine phase |
| Config reference | engineers | Every config file and key: reader layout, recipe, `metadata.yaml`, contracts, vocabulary; validated by the same schemas the engine uses | `v3/docs/CONFIG_REFERENCE.md` | Planned | engine phase |
| Test strategy | engineers | Unit tests per step, golden files per OEM template, vocabulary golden examples, shadow runs vs v2, contract tests | `v3/docs/TEST_STRATEGY.md` | Planned | engine phase |
| Versioning and change policy | engineers | How contracts, vocabulary, layouts and recipes are versioned; what is a breaking change; deprecation period for API views | `v3/docs/VERSIONING.md` | Planned | before first publish |
| Machine-readable semantics | engineers | YAML glossary, code lists and ontology that contracts and the vocabulary reference by term ID; CI check that every column has a term | `v3/semantics/*.yaml` | Planned | with contracts |

## 3. Run and support it

| Document | For | Purpose | Location | Status | When |
|---|---|---|---|---|---|
| Runbook: onboard a new OEM | engineers, analysts | From first file to first publish: inventory, crosswalk, reader layout, recipe, vocabulary, test, shadow run. Starts from the requirement-gathering [checklist](../planning/08_OEM_ONBOARDING_CHECKLIST.md). Links the onboarding readiness framework (`data_framework_design/oem_onboarding_framework/`) | `v3/runbooks/ONBOARD_OEM.md` | Planned (checklist drafted) | Kia pilot |
| Runbook: new OEM template | engineers | An OEM changed its file layout: detect, new template config, compare | `v3/runbooks/NEW_TEMPLATE.md` | Planned | Kia pilot |
| Runbook: process a delivery | operators | Upload, registry checks, runs, reading the run report, publishing | `v3/runbooks/PROCESS_DELIVERY.md` | Planned | Kia pilot |
| Runbook: blocked publish | operators | What each `block` means and how to clear it | `v3/runbooks/BLOCKED_PUBLISH.md` | Planned | before first publish |
| Runbook: replay and rollback | engineers | Rebuild silver from bronze after a config fix; roll a gold publish back | `v3/runbooks/REPLAY_ROLLBACK.md` | Planned | before first publish |
| Runbook: review queue | data stewards | Working ambiguous / unmatched items: vocabulary fix, catalogue fix, human-verified fact | `v3/runbooks/REVIEW_QUEUE.md` | Planned | Kia pilot |
| Runbook: vocabulary change | data stewards | Add a rule, run golden examples, replay both silvers | `v3/runbooks/VOCABULARY_CHANGE.md` | Planned | vocabulary phase |
| Run report guide | operators, business | How to read each section of the run report | `v3/docs/RUN_REPORT_GUIDE.md` | Planned | Kia pilot |
| Alerting and SLOs | ops | Freshness per OEM, run success, match rate targets; who is alerted, how | `v3/docs/SLO_ALERTING.md` | Later | after first production month |

## 4. Consume it

| Document | For | Purpose | Location | Status | When |
|---|---|---|---|---|---|
| API contract | application developers | OpenAPI spec of the gold API: endpoints, fields, filters, errors, versioning | `v3/api/openapi.yaml` | Planned | API phase |
| Data product sheets | application developers, business | One page per gold table: what it is, grain, freshness, owner, known limits, example queries | `v3/docs/products/<table>.md` | Planned | before first publish |
| Changelog for consumers | application developers | What changed in each gold contract version | `v3/docs/products/CHANGELOG.md` | Planned | first contract change |

## 5. Govern it

| Document | For | Purpose | Location | Status | When |
|---|---|---|---|---|---|
| Ownership (RACI) | everyone | Who owns each data product, the vocabulary, each OEM onboarding, the review queue | `v3/docs/OWNERSHIP.md` | Planned | before first publish |
| Access and security | engineers, security | Access per layer (bronze restricted), sensitivity classes, secrets, retention | `v3/docs/ACCESS_SECURITY.md` | Planned | platform phase |
| Data retention | engineers, compliance | How long landing, bronze, quarantine and ops data are kept (V3-Q09) | in Access and security | Planned | platform phase |

## 6. Learn it

| Document | For | Purpose | Location | Status | When |
|---|---|---|---|---|---|
| New-engineer onboarding guide | new team members | Reading order, first tasks, where to ask | `v3/docs/ONBOARDING.md` | Later | team grows |
| FAQ | everyone | "Why is my part unmatched?", "Why is a vehicle provisional?", "Where does this value come from?" | `v3/docs/FAQ.md` | Later | from real questions |

## 7. Writing standards for all of these

- Lead with what the reader needs; one topic per document.
- Use glossary terms with their exact names, and link the first use to [01_GLOSSARY.md](01_GLOSSARY.md).
- Tables for anything compared or listed; short paragraphs elsewhere.
- Every document has status, updated date, links and a one-line summary at the top.
- A decision is recorded once (in `04_DECISIONS.md` or an ADR) and linked, not restated.
