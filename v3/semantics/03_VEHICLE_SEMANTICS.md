# 03 — Vehicle Semantics

**Status:** Draft, for review
**Updated:** 2026-12-24
**Links:** [glossary](01_GLOSSARY.md#vehicles-veh) · [ontology](02_ONTOLOGY.md) · [vocabulary layer](../planning/02_VOCABULARY_LAYER.md) · [data dictionary](06_DATA_DICTIONARY.md#5-silvervehicle) · [identity analysis](../planning/07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md)
**Summary:** What a vehicle configuration and a vehicle SKU are, how each make identifies a SKU, which attributes describe a vehicle, how Chrome and the internal vehicle DB express it, how the two are merged, and the OEM facts that matter for matching.

## 1. The vehicle hierarchy

```
Make                 Hyundai
 └─ Model             Ioniq 5
     └─ Model Year     2024
         └─ Trim         Preferred
             └─ Vehicle Configuration   Preferred · AWD · Long Range · Luxury package   (one Chrome style)
                  └─ Vehicle SKU         the configuration as the application identifies it: its vehicle key
```

- A **vehicle configuration** ([VEH-06](01_GLOSSARY.md#veh-06-vehicle-configuration)) is one orderable version of a vehicle: one Chrome style, or one internal DB record that Chrome doesn't have.
- A **vehicle SKU** ([VEH-16](01_GLOSSARY.md#veh-16-vehicle-sku-and-vehicle-key)) is what the application sells against. Its **vehicle key** is built per make (section 3). Several configurations can share one SKU. Example: Kia 2020 Sportage LX and LX Anniversary have the same model number.
- **Accessory files** state fitment at five levels, from the whole model-year down to the SKU ([04 §4](04_ACCESSORY_SEMANTICS.md#4-fitment-statements-and-fitment-scope)).
- **The application** works at the SKU level.
- **Matching** resolves each statement to the SKUs it covers.

## 2. Attributes of a vehicle configuration

| Attribute | Term | Meaning | Canonical values (examples) | Source fields |
|---|---|---|---|---|
| `make` | [VEH-01](01_GLOSSARY.md#veh-01-make) | Brand of the vehicle | Hyundai, Genesis | Chrome division; DB `Manufacturer` |
| `model_canonical` | [VEH-02](01_GLOSSARY.md#veh-02-model) | Nameplate | Palisade, CR-V | Chrome model; DB `ModelName` |
| `model_year` | [VEH-03](01_GLOSSARY.md#veh-03-model-year) | Model year | 2026 | Chrome `modelYear`; DB `ModelYear` |
| `trim_canonical` | [VEH-04](01_GLOSSARY.md#veh-04-trim) | Trim level | Preferred, Calligraphy | Chrome `trim`; DB `TrimName` |
| `model_number` | [VEH-07](01_GLOSSARY.md#veh-07-model-number) | OEM model code | as given | Chrome `mfrModelCode`; DB `ModelNumber` |
| `package_code` | [VEH-17](01_GLOSSARY.md#veh-17-package-option-code) | OEM's package option code. Never stored with the style ID | Mazda `AA00` | Mazda feed / export `Package` |
| `powertrain` | [VEH-10](01_GLOSSARY.md#veh-10-vehicle-attribute) | Energy source | gas, hybrid, plug-in hybrid, electric | parsed from description; DB `engine_type` |
| `drivetrain` | VEH-10 | Driven wheels | fwd, rwd, awd, 4wd | Chrome `drivetrain`; DB `Drivetrain` (`FRONT_WHEEL_DRIVE`) |
| `engine` | VEH-10 | Engine spec | 1.6t, 2.5l | parsed from description |
| `transmission` | VEH-10 | Gearbox | ivt, dct, manual, cvt | parsed from description (`Essential IVT`) |
| `body_style` | VEH-10 | Body | sedan, hatchback, suv | Chrome `bodyType` (primary) |
| `doors` | VEH-10 | Passenger doors | 2, 4, 5 | Chrome `passDoors`; DB `PassDoors` |
| `seating` | VEH-10 | Seats or seating layout | 5-passenger, 7-passenger | parsed from description |
| `series` | [VEH-18](01_GLOSSARY.md#veh-18-series) | Named line of the model, beside or across its trims | n line, x-line | parsed from description or trim |
| `package` | [VEH-05](01_GLOSSARY.md#veh-05-vehicle-package) | Factory option package or edition | luxury, technology, black edition | parsed from description |
| `description` | [VEH-09](01_GLOSSARY.md#veh-09-vehicle-description) | Source text | `Essential IVT` | Chrome `name`; DB `Description` |
| `style_id` | [VEH-08](01_GLOSSARY.md#veh-08-style-id) | Chrome style ID | 481251 | Chrome `id`; DB `Package` or `Style_ID` (section 5) |

This table defines what each attribute *means*. The vocabulary (`v3/vocabulary/model.yaml`) owns the allowed *values*.

## 3. Vehicle identity per make

The model number has a different granularity per make. Measured on 2026-12-24 ([analysis §2](../planning/07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md#2-vehicle-identity)):

| Make | Vehicle key | Model number granularity | Evidence | Status |
|---|---|---|---|---|
| Honda | (make, model_year, model_number) | One SKU. Never reused across years | 0 of 245 numbers reused; one number per trim (`FL2H9VEN`) | Confirmed by data |
| Hyundai | (make, model_year, model_number) | One SKU within a year, reused across years | 61% reused across years, none shared by styles | Confirmed by data. Style ID kept, not in the key |
| Genesis | (make, model_year, model_number) | As Hyundai. Matte paint has its own number | 58% reused | As Hyundai |
| Kia | (make, model_year, model_number) | One SKU within a year. Reused before 2025. A special edition can share a number. One description can have several numbers | Kia R-18; 4% reused | Confirmed |
| Mazda | (make, model_year, model_number, package_code) | The 6-character code is the model and trim. The 4-character package code (`AA00`, `CC00`, `EP01`) completes the SKU | v2 export `Model` + `Package`; feed `TrimLevel` `KVSB83AA00` | Confirmed by data. Split rule: V3-Q26 |
| Mitsubishi | (make, model_year, model_number, style_id) | Coarse: packages and gearboxes share a number (`CE45-G` = SE, SE w/Tech, SE Black Edition) | 10% shared by styles; v2 export sends `Style` | Confirmed by data |
| Volkswagen | (make, model_year, model_number) | Reused across years (60%) | No style IDs in the DB | To confirm |

**Rules:**
- The key components are set per make in the vehicle config. The engine builds `vehicle_key` from them. No make's logic lives in code.
- `model_year` is in every key, even where the number alone is unique (Honda). One key shape for every make.
- A model number is never padded or reformatted, in any key component.

## 4. Chrome API → concepts

Chrome is the primary source: its data is the most standardized. One response holds a list of **styles**, and each style is one configuration. Field use in accy_v2 (`accy_v2/model_lookup/configs/ads_field_mapping.json`, v1.0, 2026-07-27):

| Chrome field | Type | accy_v2 column | v3 attribute | Notes |
|---|---|---|---|---|
| `id` | int | `Package` (!) | `style_id` | Identifies the configuration |
| `modelYear` | int | `ModelYear` | `model_year` | required |
| `name` | string | `Description` | `description` | Full style name, for example `Essential IVT` |
| `mfrModelCode` | string | `ModelNumber` | `model_number` | Several styles can share it |
| `trim` | string | `TrimName` | `trim` | optional |
| `bodyType[primary]` | array | — | `body_style` | primary value |
| `drivetrain` | string | `Drivetrain` | `drivetrain` | |
| `passDoors` | int | `PassDoors` | `doors` | |
| `factoryOption` | array | — | `package` (Proposed) | Packages ordered on the style |

## 5. Internal vehicle DB → concepts

`accy_v2/model_lookup/db/db_vehicle_models.csv` header: `Description, Drivetrain, Manufacturer, ModelName, ModelNumber, ModelYear, Package, PassDoors, Style_ID, TrimName, engine_type`.

| DB column | v3 attribute | Watch out for |
|---|---|---|
| `Manufacturer` | `make` | upper case (`HYUNDAI`) |
| `ModelName` | `model` → `model_canonical` | empty in older rows |
| `ModelYear` | `model_year` | |
| `ModelNumber` | `model_number` | |
| `TrimName` | `trim` → `trim_canonical` | empty in older rows |
| `Description` | `description` | older rows put the model in it (`PROLOGUE, EX`) |
| `Drivetrain` | `drivetrain` | Chrome enum style (`FRONT_WHEEL_DRIVE`) → vocabulary |
| `PassDoors` | `doors` | |
| `engine_type` | `powertrain` / `engine` | often empty |
| `Package` | `style_id` in Chrome-shaped rows, empty or a code otherwise | not a package |
| `Style_ID` | `style_id` in older rows; BMW and Toyota rows hold option codes (`Z3S`) | mixed content |

**The v2 DB mixes two record shapes and duplicates.**
- 878 rows are exact duplicates.
- Many vehicles appear twice: once Chrome-shaped (`EX AWD`, with trim and style ID) and once in the older shape (`PROLOGUE, EX`, no trim). Honda 2024 `3B4H2RE` is one example.

When the DB is loaded into v3, every row needs a source marker. Rows that are Chrome copies must not count as internal-only, or they appear as provisional vehicles (V3-Q20).

## 6. Merging Chrome and the internal DB

| Situation | Gold result |
|---|---|
| A Chrome style | One configuration. `source = chrome_api`, `provisional = false` |
| An internal record whose vehicle key matches a Chrome style | Dropped: Chrome has it. Differences are logged |
| An internal record with no Chrome match | One configuration. `source = internal_db`, `provisional = true` |
| Chrome adds a vehicle that was provisional | The Chrome style replaces it. The replacement is logged |
| **Chrome changes a vehicle already in gold** (attribute, model number, removal) | **Not applied until a person approves it.** The change goes to the review queue with old and new values ([BR-VEH-07](07_BUSINESS_RULES.md#8-vehicle-catalogue)). New vehicles are added without review |

## 7. OEM-specific facts that matter for matching

| Make | Fact | Effect | Source |
|---|---|---|---|
| Kia | A description can have 2–3 model numbers (14- and 17-character forms, for example `7GW5YCZ7ZGG097` and `7GW5YCZ7ZBS0GG097`) | All of them get the description's parts | Kia R-18 |
| Kia | The catalogue was listed twice in the April file; 2 lines differ only in `Style_ID` | Duplicates removed on description + model number | Kia R-18 |
| Kia | Trim slots hold trim + package + drivetrain (`Land AWD GT-Line Pkg`) | The vocabulary classifies each token | Kia R-17 |
| Mazda | The accessory feed carries the SKU (`TrimLevel` `KVSB83AA00` = model code + package code) | Matching skipped; SKUs verified against the catalogue | V3-D13 |
| Hyundai | Trim slots can hold a package name (`Lux` on Ioniq 5 = Luxury package on Preferred) | Vocabulary rule classifies it as a package | [analysis §3.2](../planning/07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md#32-what-the-within-trim-cases-are) |
| Hyundai / Genesis | Trim + powertrain written together (`Calli HEV`, `Night Edt.HEV`); some trims imply a fuel type (Tucson) | Vocabulary `split` and `imply` rules | accy_v2 search fixes 2026-08-31 |
| Genesis | Coupe models share a name stem (GV80 / GV80 Coupe) | Model canonicalization must not let one match the other | accy_v2 fix 2026-11-24 |
| Mitsubishi | Packages and gearboxes share a model number | Style ID is part of the vehicle key | section 3 |
| VW | Vehicle text changes between years (`Peak Edition` 2024–2025 vs `Peak` 2026) | Variant label from standardized attributes stays stable | VW §7.3 |
| VW | Lookup key `(make, model, submodel, year)` | Submodel ≈ trim for VW | VW §7.2 |
| Honda | Codes per trim in 2025 sheet names and `Model` column (`RZ2H3SE LX AWD HRV`) | Likely model numbers (2026 exports carry one per trim). **To confirm** (V3-Q21) | [03 inventory](../planning/03_SOURCE_LAYOUT_INVENTORY.md) |
