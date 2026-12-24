# 04 — Decisions and Open Questions

**Updated:** 2026-12-24

## Decided

| ID | Decision | Notes |
|---|---|---|
| V3-D01 | Layers: landing → bronze → silver → gold, each stored as tables | [01 §1](01_ARCHITECTURE.md#1-layers) |
| V3-D02 | Two pipelines: vehicle catalogue (Chrome primary, internal DB second) and accessories | |
| V3-D03 | Gold is read by the application through an API. No BI layer | |
| V3-D04 | Built on Fabric, platform-independent core (Python, Delta, adapters) | [01 §8](01_ARCHITECTURE.md#8-platform-independence-fabric-now) |
| V3-D05 | Modular step engine: shared steps, one recipe per OEM template, only the steps it needs | [01 §7](01_ARCHITECTURE.md#7-the-step-engine) |
| V3-D06 | Bronze has one table per pipeline, each storing source content whole as JSON with no parsing. `bronze.raw_sheet`: one row per sheet of a landing file, all sheets loaded, `sheet_role` (`accessory`, `labour_rate`, `unused`) set from config. `bronze.raw_vehicle`: one row per pull, Chrome and internal DB in the same table, told apart by `source`. No table between bronze and silver: the reader layout turns grids into rows as the first step of each run. Revised twice on 2026-12-23: replaces row records built before bronze, then a derived `brz_record` table | [01 §2](01_ARCHITECTURE.md#2-bronze-two-tables-everything-captured-whole) |
| V3-D07 | Headers are resolved by exact match on a per-OEM alias list, after normalizing case, spaces and punctuation. Fuzzy matching only suggests a mapping for a person to approve. It never maps a column by itself. A required column with no match blocks the file. Revised 2026-12-24 | [01 §3](01_ARCHITECTURE.md#3-bronze-to-silver-three-stages-per-oem), [CL-16](../semantics/08_CODE_LISTS.md#cl-16-header_match_method) |
| V3-D08 | Reader layouts find each value by its label and the header row by its keywords, within a scan window. A position is used only for a value with no label. Revised 2026-12-24 (was: position first, keyword fallback) | [01 §2.3](01_ARCHITECTURE.md#23-from-bronze-to-records-the-reader-layout) |
| V3-D09 | Only columns the project needs go to silver | |
| V3-D10 | OEM-calculated values (installed price, payments, rate inputs) stay in bronze only | |
| V3-D11 | Honda S / E / T markers have no price effect. Part usage is out of scope | |
| V3-D12 | Packages and kits are single SKUs | |
| V3-D13 | Mazda supplies model numbers, so it skips attachment. A fallback attachment step is out of scope for now | |
| V3-D14 | landing_zone holds original OEM files only, dated by arrival and tracked in the file manager DB. A change in data = a new upload | |
| V3-D15 | Kia: only the `Accy List` sheet | |
| V3-D16 | Labour rates are extracted only when the OEM provides them (Honda today), otherwise NULL. They run as a separate run into `gold.labour_rate`, append-only like every gold table (V3-D33) | [01 §2.6](01_ARCHITECTURE.md#26-labour-rates-honda-today-any-oem-later) |
| V3-D17 | No installed price is calculated here. Gold carries MSRP, dealer net, labour hours, and the labour rate where provided. The application calculates installed price | |
| V3-D18 | Mitsubishi and Hyundai labour-rate inputs are not extracted | |
| V3-D19 | One shared vocabulary layer normalizes vehicle text for both pipelines. Matching is a join on canonical values | [02](02_VOCABULARY_LAYER.md) |
| V3-D20 | Hand-written configs are YAML (see below). Generated data (keyword lists, run results) are not config | |
| V3-D21 | References: accy_v2 is the main current architecture, VW is the MVP for new ideas. Neither is adopted as is | |
| V3-D22 | Design docs live in `v3/planning/` | |
| V3-D23 | Capture rules: used range only, row-by-row streaming, a size limit per sheet, a warning for formula cells with no saved value. the bronze `data` column is read by the pipeline, never through a SQL endpoint | [01 §2.5](01_ARCHITECTURE.md#25-risks-and-how-they-are-handled) |
| V3-D24 | Metadata is declared in config (`metadata.yaml` + one contract per table) and written by the engine, never by steps. A write missing a required metadata field fails | [05](05_METADATA.md) |
| V3-D25 | Chrome responses are a few MB, smaller than the accessory files. No sizing concern for `bronze.raw_vehicle` (closes V3-Q10) | |
| V3-D26 | `v3/semantics/` is the single source of definitions (terms, ontology, dictionary, rules, code lists). Contracts, configs and the vocabulary refer to its IDs. Markdown now, a machine-readable YAML version when contracts are built | [semantics](../semantics/README.md) |
| V3-D27 | Tables are named `<layer>.<table>` (`bronze.raw_sheet`, `silver.accessory_fitment`, `gold.vehicle_catalogue`); the `slv_` / `gld_` prefixes are retired | [semantics conventions](../semantics/README.md#names) |
| V3-D28 | OEMs are isolated. Gold is published per OEM, replacing only that OEM's rows. A failure for one OEM never affects another. One run per OEM at a time | [01 §6](01_ARCHITECTURE.md#6-gold-and-serving) |
| V3-D29 | A Chrome change to a vehicle already in gold (attribute, model number, removal) is applied only after a person approves it in the review queue. New vehicles are added without review. Better automatic checks may replace manual approval later | [03 §6](../semantics/03_VEHICLE_SEMANTICS.md#6-merging-chrome-and-the-internal-db), BR-VEH-07 |
| V3-D30 | Silver is rebuilt in full from the current bronze set on every run. Only capture is incremental | [01 §3](01_ARCHITECTURE.md#3-bronze-to-silver-three-stages-per-oem) |
| V3-D31 | Versions (template, layout, recipe, vocabulary, contracts, code) are recorded on the run as content hashes and the git SHA. Rows carry only their run ID and source reference | [05 §1](05_METADATA.md#1-principles) |
| V3-D32 | Seven ops tables (`run`, `step`, `issue`, `quarantine`, `header_map`, `publish`, `watermark`) plus `review_queue` | [dictionary §10](../semantics/06_DATA_DICTIONARY.md#10-ops-tables) |
| V3-D33 | Every gold table (accessory fitment, vehicle catalogue, labour rate) is append-only. Each run appends the OEM's rows as one batch. After its checks pass, the batch is promoted to valid and the previous one becomes invalid. Rollback makes an earlier batch valid. No row-by-row updates, no SCD2. The label is kept per batch in `ops.publish`. Revised 2026-12-24 (was: current table + snapshot history). Closes V3-Q29, V3-Q30 | [01 §6](01_ARCHITECTURE.md#6-gold-and-serving), [PIP-17](../semantics/01_GLOSSARY.md#pip-17-history-append-only-batches) |
| V3-D34 | Every column is defined in one place: the data dictionary, generated from the contracts once they exist. Other docs link to it and don't repeat columns. Terms live only in the glossary, codes only in the code lists, rules only in the business rules | [dictionary](../semantics/06_DATA_DICTIONARY.md) |
| V3-D35 | The API reads gold through the SQL endpoint. A publish is marked `published` only once the endpoint shows the new `publish_id` (closes V3-Q03) | [01 §6](01_ARCHITECTURE.md#6-gold-and-serving) |
| V3-D36 | A vehicle SKU is identified by its vehicle key (make, model year, model number, plus package option code and / or style ID where the make needs them), with the components set per make. A configuration (Chrome style) is one catalogue row, and several can share a SKU | [03 §3](../semantics/03_VEHICLE_SEMANTICS.md#3-vehicle-identity-per-make), [analysis](07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md) |
| V3-D37 | The fitment rule: a statement fits every vehicle SKU of its make, model and year that satisfies every constraint it names (trim, series, fuel type, other attribute, package option, SKU). Unnamed constraints don't narrow. Unclassified tokens go to review. Closes V3-Q28 | [04 §4.4](../semantics/04_ACCESSORY_SEMANTICS.md#44-resolving-a-statement-to-vehicles) |
| V3-D38 | Package option code and Chrome style ID are two separate values in separate columns (`package_code`, `style_id`). A vehicle may have either, both or neither. Closes V3-Q25 | [VEH-17](../semantics/01_GLOSSARY.md#veh-17-package-option-code) |
| V3-D39 | OEM and manufacturer are the same thing: the company that builds the vehicles and supplies the data. Make is the brand of the vehicle. One OEM sells under one or more makes (Hyundai → Hyundai, Genesis). OEM drives the accessory side (deliveries, templates, onboarding). Make drives the vehicle side (Chrome pulls, catalogue, vocabulary, vehicle key). Revised 2026-12-24: `make` kept, not retired | [SRC-01](../semantics/01_GLOSSARY.md#src-01-oem), [VEH-01](../semantics/01_GLOSSARY.md#veh-01-make) |
| V3-D40 | Per-OEM fitment meanings are confirmed with the OEM at onboarding and set in its config, with no defaults: what a general trim means (`general_trim_means`), how duplicate part × SKU rows are handled (`duplicate_fitment`, closes V3-Q31), and how series, packages and attributes are written. An OEM goes live only when the onboarding checklist is complete | [checklist](08_OEM_ONBOARDING_CHECKLIST.md) |
| V3-D41 | Series are part of the vehicle configuration (`series` attribute). How a series relates to fitment, and how to interpret each OEM's file, is confirmed per OEM at onboarding. Closes V3-Q32 | [VEH-18](../semantics/01_GLOSSARY.md#veh-18-series), [checklist §3](08_OEM_ONBOARDING_CHECKLIST.md#3-part-to-vehicle-relationship) |
| V3-D42 | Each ingestion (one file, or a group of files submitted together) is new data and becomes new gold batches, one per **batch unit**: table × OEM × model (vehicle catalogue: make × model year). Each unit is checked and promoted on its own, so a model with an issue is held back alone. Same for Honda per-model files and full files. `batch_unit: oem` is available for all-or-nothing. Closes V3-Q01 | [01 §6](01_ARCHITECTURE.md#6-gold-and-serving) |
| V3-D43 | Out of scope for now: tracking parts or models missing from a new delivery, and an interpretation baseline with consistency checks across deliveries. Whatever is delivered is processed and served. Issues in the delivered data go to review | [checklist §7](08_OEM_ONBOARDING_CHECKLIST.md#7-out-of-scope-for-now) |

### V3-D20: YAML for configs

Recommended, with guard rails:
- **For:** comments (the reason for a rule sits next to it), easier to read and review in a PR, already used for accy_v2's modular configs and the Kia / VW configs.
- **Risk:** YAML guesses types:
  - `NO` becomes `false`, `on` becomes `true`;
  - `5.0` becomes a number, `3.8` loses its exact text;
  - part numbers such as `08P17-30A-110` or `0123` must stay strings.

  accy_v2's `genesis/translator.yaml` already has to quote `'3.8': '3.8'` because of this.
- **Guard rails:**
  - load with `yaml.safe_load`;
  - validate every config against a schema (pydantic) that declares the types, so a guessed type fails at load, not halfway through a run;
  - quote all codes and part numbers;
  - run `yamllint` in CI.
- **JSON stays where machines write and read:** generated keyword lists, API payloads, and the `data` column of both bronze tables.

## Open

| ID | Question | Why it matters |
|---|---|---|
| V3-Q02 | Does the Chrome API give last-modified dates or a change feed? How far back are past years re-pulled to catch corrections, and how often? | Incremental load by change date vs re-pull and compare (changes then go to approval, V3-D29) |
| V3-Q04 | Who works the review queue (unmatched / ambiguous), and with what tool? | Review queue design |
| V3-Q05 | Labour rate key: is (oem, model, model_year, province) enough, or is the trim needed? | `gold.labour_rate` grain |
| V3-Q06 | Prelude and Ridgeline in the May 2026 delivery have the older rate table. Stale, or intended? | Whether "rates differ in one delivery" is a warning or a block |
| V3-Q07 | Which branch does v3 work go on (e.g. `feature/v3-architecture` from `dev`)? | Repo workflow |
| V3-Q08 | What text-length limit does the Fabric Lakehouse SQL endpoint apply on your capacity? | Confirms that the bronze `data` column must stay out of SQL queries, or whether gold text columns are affected too |
| V3-Q09 | How long is bronze kept, and who may read it? | Bronze holds every sheet, including business data the project doesn't use |
| V3-Q11 | Is a powertrain variant (Sorento Hybrid, Outlander PHEV) its own model, or a model plus a powertrain attribute? One rule per make | Model canonicalization and matching ([VEH-02](../semantics/01_GLOSSARY.md#veh-02-model)) |
| V3-Q12 | Is a part number unique across makes of one OEM (Hyundai / Genesis)? | Accessory identity ([ACC-02](../semantics/01_GLOSSARY.md#acc-02-part-number)) |
| V3-Q13 | Does the application need bundle codes (`PKG Code`)? | Whether `bundle_code` reaches gold ([ACC-04](../semantics/01_GLOSSARY.md#acc-04-bundle-code)) |
| V3-Q14 | Is a common accessory category / group list across OEMs wanted? | Category columns ([ACC-08](../semantics/01_GLOSSARY.md#acc-08-accessory-category)) |
| V3-Q15 | What does `SOS` mean (start of sale?), and are outgoing, sell-down and removed parts served to the application? | Part status ([ACC-10](../semantics/01_GLOSSARY.md#acc-10-part-status)) |
| V3-Q16 | Are Kia `Suggested Base Retail Price` and Honda `List Price` / `Price` MSRP? Is the currency CAD (v2 output says USD)? | MSRP mapping ([PRC-01](../semantics/01_GLOSSARY.md#prc-01-msrp)) |
| V3-Q17 | Are Hyundai `DNET`, Kia `Dealer Cost`, Mitsubishi `DNP $`, Honda `Dealer Net` and Honda 2025 `Cost` the same concept? | Dealer net ([PRC-02](../semantics/01_GLOSSARY.md#prc-02-dealer-net)) |
| V3-Q18 | What is Honda `FRT`, and is VW `laborTime` hours × 100? | Labour hours ([PRC-03](../semantics/01_GLOSSARY.md#prc-03-labour-hours)) |
| V3-Q19 | What are Mazda `PartResidualVal` and Honda `Residual-ized $`, and are they needed? | Residual value ([PRC-08](../semantics/01_GLOSSARY.md#prc-08-residual-value)) |
| V3-Q20 | Which rows of `db_vehicle_models.csv` are internal entries and which are Chrome copies? | Otherwise Chrome copies look like provisional vehicles ([03 §4](../semantics/03_VEHICLE_SEMANTICS.md#5-internal-vehicle-db--concepts)) |
| V3-Q21 | Are the Honda 2025 codes in sheet names (`RZ2H3SE`) model numbers? | Honda 2025 matching |
| V3-Q22 | VW's master has no MSRP or dealer price, and Mazda no dealer price. Is MSRP required for every OEM? | Required core in `silver.accessory_fitment` |
| V3-Q23 | What are Kia `MOS`, `Rolling 12` and `Focus List`? | They look like sales figures; kept in bronze only |
| V3-Q24 | Is a labour rate effective from the delivery date or the file's publication date? | `effective_from` on `gold.labour_rate` |
| V3-Q26 | Mazda: is `TrimLevel` always 6 characters of model code + 4 of package code? | Mazda SKU parsing |
| V3-Q27 | Does any OEM state exterior colour on its own, rather than through a package or SKU? | Whether colour becomes a vehicle attribute |
| V3-Q34 | Confirm the batch unit: per model for every OEM (recommended, so one model's issue doesn't hold back the rest), or per whole OEM for the full-file OEMs? | Gold batch granularity (V3-D42) |
