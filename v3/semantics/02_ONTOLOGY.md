# 02 — Ontology

**Status:** Draft, for review
**Updated:** 2026-12-24
**Links:** [glossary](01_GLOSSARY.md) · [vehicles](03_VEHICLE_SEMANTICS.md) · [accessories](04_ACCESSORY_SEMANTICS.md) · [data dictionary](06_DATA_DICTIONARY.md)
**Summary:** The concepts of the domain, how they relate (with cardinality), what identifies each one, what is always true, and how they change over time. Tables follow from this model, not the other way round.

## 1. The concept map

```
 SOURCES                                    VEHICLES
 ───────                                    ────────
 OEM ─sells under 1..*─► Make ─has 1..*─► Model ─offered in 1..*─► Model Year Offering
  │                                                                  │ has 1..*
  │ sends 1..*                                                       ▼
  ▼                                                                 Trim
 Delivery ─contains 1..*─► Landing File ─has 1..*─► Sheet            │ comes as 1..*
                               │ follows 1                │ has 1     ▼
                               ▼                          ▼        Vehicle Configuration ── belongs to ──► Vehicle SKU (vehicle key)
                            Template ◄─ described by ─ Sheet Role   │   (style ID, or internal record ID)
                               │ 1                                  │ has 0..* Vehicle Attributes
                               ▼                                    │ described by 0..1 Style ID (Chrome)
                            Reader Layout                           │ recorded from 1..2 Sources (Chrome, internal DB)
                                                                     ▲
 ACCESSORIES                                FITMENT                  │
 ───────────                                ───────                  │
 OEM ─sells 1..*─► Accessory ─stated in 1..*─► Fitment Statement     │
   (oem, part number) │                         (model, year span,   │
                      │ priced by 0..1           trim set | model #) │
                      ▼                              │ expands to 1..*
                    Price Point                      ▼               │
                    (MSRP, dealer net,          Fitment Statement Row ─resolves to 0..*─► Fitment ──fits 1─┘
                     labour hours)              (part × model × year × trim)              (part × model number × year)
                                                     │ outcome 1                      
                                                     ▼                               
                                                Match Outcome (matched | ambiguous | unmatched) ─► Review Item

 LABOUR                                     VOCABULARY
 ──────                                     ──────────
 Landing File ─may state 0..*─► Labour Rate Vehicle Attribute ─allows 1..*─► Canonical Value ◄─maps to─ Alias (1..*)
   (oem, model, model year, province,          (powertrain, drivetrain, trim…)       scope: global | make | model
    effective_from)
```

Reading it: an OEM sends deliveries of landing files. Each sheet of a file has a role. The accessory sheets contain fitment statements, and each statement expands into rows of part × model × year × trim. Matching resolves each row to zero or more vehicle configurations. A row with exactly the right configurations becomes fitments; any other outcome becomes a review item.

## 2. Concepts and identity

| Concept | Term | Identified by | Lives in |
|---|---|---|---|
| OEM | [SRC-01](01_GLOSSARY.md#src-01-oem) | `oem` | config |
| Make | [VEH-01](01_GLOSSARY.md#veh-01-make) | `make` (canonical) | vocabulary |
| Model | [VEH-02](01_GLOSSARY.md#veh-02-model) | (`make`, `model_canonical`) | vocabulary |
| Model Year Offering | [VEH-11](01_GLOSSARY.md#veh-11-offering) | (`make`, `model_canonical`, `model_year`) | derived from the catalogue |
| Trim | [VEH-04](01_GLOSSARY.md#veh-04-trim) | (`make`, `model_canonical`, `model_year`, `trim_canonical`) | vocabulary + catalogue |
| Vehicle Configuration | [VEH-06](01_GLOSSARY.md#veh-06-vehicle-configuration) | `style_id` (Chrome) or internal record ID | `gold.vehicle_catalogue` |
| Vehicle SKU | [VEH-16](01_GLOSSARY.md#veh-16-vehicle-sku-and-vehicle-key) | `vehicle_key` = (`make`, `model_year`, `model_number` [, `package_code`] [, `style_id`]), components per make | `gold.vehicle_catalogue` (column), `gold.accessory_fitment` |
| Delivery | [SRC-02](01_GLOSSARY.md#src-02-delivery) | `batch_id` | file registry |
| Landing File | [SRC-03](01_GLOSSARY.md#src-03-landing-file) | `file_id` (content: `sha256`) | file registry |
| Sheet | [SRC-06](01_GLOSSARY.md#src-06-sheet) | (`file_id`, `sheet`) | `bronze.raw_sheet` |
| Vehicle Pull | [SRC-10](01_GLOSSARY.md#src-10-vehicle-pull) | `pull_id` | `bronze.raw_vehicle` |
| Accessory | [ACC-01](01_GLOSSARY.md#acc-01-accessory) | (`oem`, `part_number`) | silver / gold accessory tables |
| Fitment Statement Row | [FIT-01](01_GLOSSARY.md#fit-01-fitment-statement) | (`oem`, `part_number`, `model_canonical`, `model_year`, `trim_canonical`) | `silver.accessory_fitment` |
| Fitment | [FIT-04](01_GLOSSARY.md#fit-04-fitment) | (`oem`, `part_number`, `vehicle_key`) | `gold.accessory_fitment` |
| Labour Rate | [PRC-04](01_GLOSSARY.md#prc-04-labour-rate) | (`oem`, `model_canonical`, `model_year`, `province`, `effective_from`) | `gold.labour_rate` |
| Review Item | [FIT-12](01_GLOSSARY.md#fit-12-review-queue) | (`oem`, match key, `model_year`) | `ops.review_queue` |

**Two kinds of identity.** A **business key** (above) identifies the same thing across deliveries. A **source key** identifies the row it was read from. Both are kept on every silver and gold row ([../planning/05_METADATA.md §2](06_DATA_DICTIONARY.md#1-identifiers)).

## 3. Relationships

| Subject | Relationship | Object | Cardinality | Notes |
|---|---|---|---|---|
| OEM | sends | Delivery | 1 → 0..* | |
| Delivery | contains | Landing File | 1 → 1..* | Honda: one file per model |
| Landing File | follows | Template | * → 1 | detected from content |
| Landing File | has | Sheet | 1 → 1..* | a CSV has one |
| Sheet | has | Sheet Role | * → 1 | `accessory`, `labour_rate`, `unused` |
| Landing File | supersedes | Landing File | 0..1 → 0..1 | same OEM, same scope |
| OEM | sells under | Make | 1 → 1..* | Hyundai → Hyundai, Genesis |
| Make | has | Model | 1 → 1..* | |
| Model | is offered in | Model Year Offering | 1 → 1..* | |
| Model Year Offering | has | Trim | 1 → 1..* | |
| Trim | comes as | Vehicle Configuration | 1 → 1..* | drivetrain, engine, package… differ |
| Vehicle Configuration | belongs to | Vehicle SKU | * → 1 | SKU by vehicle key; components per make |
| Vehicle Configuration | shares a description with | Vehicle Configuration | * ↔ * | Kia: up to 3 numbers per description |
| Vehicle Configuration | is recorded by | Source (Chrome, internal DB) | 1 → 1..2 | survivorship picks values |
| OEM | sells | Accessory | 1 → 0..* | |
| Accessory | is stated in | Fitment Statement | 1 → 1..* | per delivery, possibly several rows |
| Fitment Statement | expands to | Fitment Statement Row | 1 → 1..* | years × trims |
| Fitment Statement Row | resolves to | Vehicle Configuration | * → 0..* | through matching |
| Fitment | joins | Accessory and Vehicle Configuration | * ↔ * | the gold grain |
| Landing File | states | Labour Rate | 1 → 0..* | Honda only today |
| Vehicle Attribute | allows | Canonical Value | 1 → 1..* | |
| Alias | maps to | Canonical Value | * → 1 | scoped global / make / model |

## 4. Invariants (always true)

| ID | Invariant | Where it is enforced | Source |
|---|---|---|---|
| ONT-01 | A vehicle key identifies exactly one vehicle SKU. Its components are set per make, because a model number alone identifies a SKU only for some makes (Honda), a SKU per year for others (Hyundai, Kia), and needs a package code or style for the rest (Mazda, Mitsubishi). A SKU can cover several configurations | catalogue merge; DQ on `gold.vehicle_catalogue` | Kia R-18; [identity analysis](../planning/07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md#2-vehicle-identity) |
| ONT-02 | A model number may be reused in another model year. Identity therefore always includes `model_year` | business key | Kia R-18 (Sedona LX FWD 2019–2021) |
| ONT-03 | One vehicle description can carry several model numbers. Each is its own configuration and gets the description's parts | catalogue, matching | Kia R-18 (108 in 2025+) |
| ONT-04 | An accessory is identified by part number within an OEM. Its part number is never changed | business key; BR-PN rules | Kia R-01a, V3 no-padding rule |
| ONT-05 | Every fitment statement row has at least one trim, or the OEM's blank-trim setting says how to read it. Otherwise it is an orphaned record | silver DQ | Kia R-08, accy_v2 `orphaned_record_rule` |
| ONT-06 | A fitment points to a configuration that exists in `gold.vehicle_catalogue` for that model year | gold publish check | V3 §5 |
| ONT-07 | An orphaned record and a missing model number are different failures and are never reported as each other | reason codes | 2026-11-24 correction |
| ONT-08 | Every source row ends in silver or in quarantine. None is dropped silently | reconciliation | Kia G-01 |
| ONT-09 | A canonical value has one spelling. An alias maps to exactly one canonical value within its scope | vocabulary load check | V3 vocabulary §4 |
| ONT-10 | A labour rate exists only if the OEM provided it. Its absence means NULL, not zero | silver contract | V3-D16 |
| ONT-11 | A vehicle known only from the internal DB is provisional. When Chrome has the same key, the Chrome record replaces it | catalogue merge | V3 §4 |
| ONT-12 | A package or kit is one accessory (one SKU), not the sum of its components | silver recipe | V3-D12 |

## 5. Lifecycles

### 5.1 Landing file

```
registered ──capture ok──► captured ──superseded by a newer file of the same scope──► superseded
    │
    ├─ same sha256 as an existing file ──► rejected_duplicate
    └─ unreadable / wrong content ────────► rejected_unreadable
```

### 5.2 Vehicle configuration (gold catalogue)

```
internal DB only ──► provisional ──Chrome publishes same key──► confirmed (source = chrome_api)
Chrome ─────────────────────────────────────────────────────► confirmed
confirmed ──Chrome changes it──► review queue ──approved──► changed in gold (previous publish kept in history)
confirmed ──no longer in either source──► review queue ──approved──► removed from gold (kept in history)
```

### 5.3 Accessory (as the OEM reports it)

```
in_development (TBD) ──► new ──► active ──► outgoing ──► sell_down ──► removed
```

Not every OEM reports every stage ([05_OEM_CROSSWALK.md](05_OEM_CROSSWALK.md)). Active is the default when no status is given.

### 5.4 Fitment statement row → fitment

```
silver row ──match──┬─ matched (≥1 configuration, decidable) ──► gold.accessory_fitment rows
                    ├─ ambiguous (several, attributes can't decide) ──► review item
                    └─ unmatched (none) ──► review item (missing model number)
review item ──resolved (vocabulary fix | catalogue fix | human-verified fact)──► next run re-matches
```

## 6. Scope boundaries

| In scope | Out of scope (for now) | Why |
|---|---|---|
| Accessory, fitment, MSRP, dealer net, labour hours, labour rate (Honda) | Installed price | The application calculates it (V3-D17) |
| Packages as single SKUs | Package components | V3-D12 |
| Fitment markers as "fits / doesn't fit" | Part usage meaning of `S`, `E`, `T` | V3-D11 |
| Model numbers supplied by the OEM (Mazda), verified | Fallback attachment when Mazda omits them | V3-D13 |
| Descriptions as given | Correcting descriptions or translations | Kia R-12, R-13 |
