# OEM Accessories v3

**Status:** Planning
**Updated:** 2026-12-23

v3 rebuilds the solution as a layered ELT platform (landing → bronze → silver → gold) with two pipelines:

| Pipeline | Sources | Gold data product |
|---|---|---|
| **Vehicle catalogue** | Chrome API (primary), internal vehicle DB (vehicles Chrome doesn't have yet) | `vehicle_catalogue`: the source of truth for which vehicle configurations exist in which year, with model numbers |
| **Accessories** | OEM batch files (Excel / CSV) | `accessory_fitment`: one row per part per vehicle (model number, year), ready for the application |

Both pipelines run on one modular step engine and share one vocabulary layer. Gold is served to the application through an API.

## Planning documents

| Doc | What it covers |
|---|---|
| [planning/01_ARCHITECTURE.md](planning/01_ARCHITECTURE.md) | Layers, pipelines, step engine, platform independence, governance and observability |
| [planning/02_VOCABULARY_LAYER.md](planning/02_VOCABULARY_LAYER.md) | The shared definition layer that both pipelines use to describe vehicles the same way |
| [planning/03_SOURCE_LAYOUT_INVENTORY.md](planning/03_SOURCE_LAYOUT_INVENTORY.md) | How each OEM's files are laid out, from the landing zone review |
| [planning/04_DECISIONS.md](planning/04_DECISIONS.md) | Decisions made and questions still open |
| [planning/05_METADATA.md](planning/05_METADATA.md) | What metadata is captured at landing, bronze, silver, gold and per run, and how config enforces it |
| [planning/06_DESIGN_REVIEW.md](planning/06_DESIGN_REVIEW.md) | Critique of 01–05: what will break, what to simplify, what to keep, and what was decided |
| [planning/07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md](planning/07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md) | Evidence: how each make identifies a vehicle SKU, and how specific fitment is. Scripts in `planning/analysis/` |
| [planning/08_OEM_ONBOARDING_CHECKLIST.md](planning/08_OEM_ONBOARDING_CHECKLIST.md) | Requirement gathering per OEM before integration: vehicle identity, part to vehicle relationship, duplicates, columns, prices. Each answer sets a config value |

## Semantics (definitions)

[semantics/README.md](semantics/README.md) is the single source of definitions: [glossary](semantics/01_GLOSSARY.md), [ontology](semantics/02_ONTOLOGY.md), [vehicle](semantics/03_VEHICLE_SEMANTICS.md) and [accessory](semantics/04_ACCESSORY_SEMANTICS.md) semantics, [OEM crosswalk](semantics/05_OEM_CROSSWALK.md), [data dictionary](semantics/06_DATA_DICTIONARY.md), [business rules](semantics/07_BUSINESS_RULES.md), [code lists](semantics/08_CODE_LISTS.md) and the [documentation map](semantics/09_DOCUMENTATION_MAP.md).

## References (not adopted, used for ideas)

- **accy_v2** (`accy_v2/`): the main current architecture (Hyundai/Genesis, Mazda, Mitsubishi on `core/base_pipeline.py`).
- **VW MVP** (`source_code/VW/`): the most recent build, used to try out a new structure.
