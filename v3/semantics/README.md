# v3 Semantics

**Status:** Draft, for review
**Updated:** 2026-12-23
**Summary:** The single place where every v3 concept, column, code and rule is defined. Other docs, configs, contracts and the vocabulary layer refer to the IDs defined here. They don't define terms themselves.

## Why this exists

The same thing has been named differently across versions and OEMs. Dealer price alone appears as:
- `DNET` (Hyundai, accy_v2);
- `Dealer Cost` (Kia);
- `DNP $` (Mitsubishi);
- `Dealer Net` (Honda 2026);
- `Cost` (Honda 2025).

In accy_v2 the vehicle DB column `Package` actually holds the Chrome style ID. "Orphaned record" was once used for a failed model-number lookup. Problems like these cause wrong matches and wrong reports without anyone noticing. A shared vocabulary only works if the business words under it are defined first.

## The documents

| Doc | Answers | Use it when |
|---|---|---|
| [01_GLOSSARY.md](01_GLOSSARY.md) | What does this word mean? | Reading or writing anything about the project |
| [02_ONTOLOGY.md](02_ONTOLOGY.md) | How do the concepts relate, and what is always true? | Designing tables, keys, matching, the API |
| [03_VEHICLE_SEMANTICS.md](03_VEHICLE_SEMANTICS.md) | What is a vehicle configuration, and how do Chrome and the internal DB describe one? | Working on the vehicle catalogue pipeline |
| [04_ACCESSORY_SEMANTICS.md](04_ACCESSORY_SEMANTICS.md) | What is an accessory, a fitment, a price? | Working on the accessories pipeline |
| [05_OEM_CROSSWALK.md](05_OEM_CROSSWALK.md) | What does each OEM provide, under what name, and what is common? | Onboarding an OEM, writing a reader layout or recipe |
| [06_DATA_DICTIONARY.md](06_DATA_DICTIONARY.md) | What is in each column of each table? | Writing contracts, the API, queries |
| [07_BUSINESS_RULES.md](07_BUSINESS_RULES.md) | Which rules apply, where, and how strictly? | Writing steps, DQ rules, reviews |
| [08_CODE_LISTS.md](08_CODE_LISTS.md) | What does each code or enumeration value mean? | Reading a flag, a status, a marker |
| [09_DOCUMENTATION_MAP.md](09_DOCUMENTATION_MAP.md) | Which other documents does the team need? | Planning documentation work |

How they fit together:

```
                    01 GLOSSARY  (every term, one definition, one ID)
                         │ defines
        ┌────────────────┼──────────────────┬─────────────────────┐
        ▼                ▼                  ▼                     ▼
  02 ONTOLOGY      03 VEHICLE / 04 ACCESSORY     07 BUSINESS RULES    08 CODE LISTS
  concepts and     domain detail, examples,      rules over the       values a column
  relationships    v2 and source mappings        concepts             may hold
        │                │                          │                     │
        └────────────────┴──────────┬───────────────┴─────────────────────┘
                                    ▼
                          06 DATA DICTIONARY   (every column → a term, rules, a code list)
                                    │ is the source for
                                    ▼
             contracts (v3/contracts/*.yaml) · vocabulary (v3/vocabulary/) · API docs
                                    ▲
                          05 OEM CROSSWALK     (each OEM's source columns → terms)
```

## Conventions

### Term IDs

Every term has a stable ID. IDs are never reused or renumbered. A retired term keeps its ID with status `Retired`.

| Prefix | Domain |
|---|---|
| `SRC-` | Sources and deliveries: OEMs, files, sheets, pulls |
| `VEH-` | Vehicles |
| `ACC-` | Accessories |
| `PRC-` | Pricing and labour |
| `FIT-` | Fitment and matching |
| `DQ-` | Data quality |
| `PIP-` | Pipeline and platform |

Business rules use `BR-` (07). Code lists use `CL-` (08).

### Names

| Thing | Style | Example |
|---|---|---|
| Concept (in prose) | Title Case | Vehicle Configuration |
| Table | `layer.snake_case` | `gold.vehicle_catalogue` |
| Column | `snake_case` | `model_number` |
| Audit column | `_snake_case` | `_source_key` |
| Code value | `snake_case` | `sell_down` |
| Language suffix | `_en`, `_fr` | `accessory_name_fr` |

### Status of a definition

| Status | Meaning |
|---|---|
| **Confirmed** | Agreed with the business, or proven from the data |
| **Proposed** | The design's recommendation, not yet agreed |
| **To confirm** | A question is open. It's listed in [../planning/04_DECISIONS.md](../planning/04_DECISIONS.md) |
| **Retired** | No longer used. Kept so old references still resolve |

### Previous-version references

Every definition says what v2 (and, where relevant, the onboarding framework, Kia and VW) called it and where. Paths are relative to the repository root, for example `accy_v2/oems/hyundai/config/schemas/intermediate.yaml`. These references explain history. They are not part of v3.

## Changing a definition

1. Change the term in 01, and in the domain doc (03 or 04) if it has a section there.
2. Update every column in 06 that links to it, and every rule in 07.
3. If the change alters what a stored value means, it's a contract change: raise the contract version ([../planning/05_METADATA.md §8](../planning/05_METADATA.md#3-definitions-contracts)).
4. Record the decision in [../planning/04_DECISIONS.md](../planning/04_DECISIONS.md).

A machine-readable YAML version of the glossary, code lists and ontology is planned for when the engine and contracts are built ([09](09_DOCUMENTATION_MAP.md)). Until then these Markdown files are the source.
