# 01 — Glossary

**Status:** Draft, for review
**Updated:** 2026-12-24
**Links:** [ontology](02_ONTOLOGY.md) · [data dictionary](06_DATA_DICTIONARY.md) · [rules](07_BUSINESS_RULES.md) · [code lists](08_CODE_LISTS.md)
**Summary:** One definition per term, each with an ID, its business meaning, the words OEMs use for it, what earlier versions called it, where it lives in v3, and its status. Conventions are in the [README](README.md#conventions).

**Index**
- [Sources and deliveries (SRC)](#sources-and-deliveries-src)
- [Vehicles (VEH)](#vehicles-veh)
- [Accessories (ACC)](#accessories-acc)
- [Pricing and labour (PRC)](#pricing-and-labour-prc)
- [Fitment and matching (FIT)](#fitment-and-matching-fit)
- [Data quality (DQ)](#data-quality-dq)
- [Pipeline and platform (PIP)](#pipeline-and-platform-pip)

---

## Sources and deliveries (SRC)

### SRC-01 OEM
The vehicle manufacturer: **OEM and manufacturer are the same thing**. The company that builds the vehicles and supplies their accessory data. One OEM can sell vehicles under more than one make.
- **Business meaning:** the owner of the deliveries and their file templates. Onboarding, delivery rules, reader layouts and recipes are per OEM.
- **Examples:** Hyundai (Hyundai Canada) sells the makes Hyundai and Genesis, in one file. Kia, Mazda, Mitsubishi, Honda and VW each deliver one make today.
- **Also called:** manufacturer.
- **Previous versions:** accy_v2 uses the OEM as the pipeline name (`accy_v2/oems/<oem>/`). `hyundai_genesis` is a combined pipeline.
- **v3:** `oem` on the file registry, bronze, and the silver and gold accessory and labour rate tables.
- **Not to be confused with:** [VEH-01 Make](#veh-01-make), the brand on the vehicle. **Trap:** the v2 vehicle DB column `Manufacturer` holds the make (`GENESIS`), not the OEM.
- **Status:** Confirmed (wording revised 2026-12-24)

### SRC-02 Delivery
The set of files an OEM sent together, at one time. Also called a **batch**.
- **Business meaning:** the unit of "what's new from this OEM". Comparisons between deliveries ("what changed since last month") are made at this level.
- **Example:** Honda 2026-05-04: 11 workbooks, one per model.
- **Previous versions:** the dated folders in `landing_zone/2026/<OEM>/<date>/`.
- **v3:** `batch_id`, created by the file registry at upload.
- **Status:** Confirmed

### SRC-03 Landing File
One original file exactly as the OEM sent it. It is never edited. A change to the data arrives as a new file.
- **v3:** a row in the file registry (`file_id`), stored in `landing_zone/`.
- **Not to be confused with:** a working copy someone edited (for example `Hyundai_ACCY_2025-09.xlsx`). That is not a landing file and must not be registered as one.
- **Status:** Confirmed (V3-D14)

### SRC-04 File Registry
The record of every landing file: hash, arrival, uploader, status, detected template, duplicate and supersede links. Also called the **file manager DB**.
- **v3:** [06 §1](06_DATA_DICTIONARY.md#2-file-registry).
- **Status:** Confirmed (that it exists). Its fields are Proposed

### SRC-05 Template
One version of an OEM's file layout. An OEM changes template when the structure of its files changes.
- **Example:** Honda 2025 (one sheet per trim) and Honda 2026 (hidden `_DATA` sheet with a trim matrix) are two templates.
- **v3:** `template` on the reader layout and in `ops`. Detected from file content (`detected_template` in the file registry).
- **Status:** Proposed

### SRC-06 Sheet
One worksheet of a landing file, or the whole of a CSV file. The unit of capture into bronze.
- **v3:** one row in `bronze.raw_sheet`.
- **Status:** Confirmed

### SRC-07 Sheet Role
What a sheet is used for: `accessory`, `labour_rate` or `unused`. Set from the OEM config by sheet-name pattern.
- **v3:** `bronze.raw_sheet.sheet_role`, code list [CL-01](08_CODE_LISTS.md#cl-01-sheet_role).
- **Status:** Confirmed (V3-D06)

### SRC-08 Reader Layout
The config that describes, for one template, where things are in a sheet: header row, context cells, data range, placeholder texts, sheet roles. Values are read by position first, with a keyword scan of the top rows as fallback.
- **Previous versions:** spread over accy_v2 step 1 code (for example `oems/mitsubishi/pipeline/step1_validation.py`, model from cell A1) and `upstream.yaml` keyword detection.
- **v3:** `oems/<oem>/<template>.yaml`, applied as the first bronze → silver step.
- **Status:** Confirmed (V3-D08)

### SRC-09 Context Value
A value that sits outside the data table but applies to every row of it: model, model year, publication date, or the sheet name itself.
- **Example:** Honda `_DATA` sheet C2 = model, C3 = model year, C4 = publication date. Mitsubishi sheet name `2026 PHEV` = year + model.
- **Previous versions:** accy_v2 `meta_data` dict (`run_step3_5_extract_vehicle_year`).
- **Status:** Confirmed

### SRC-10 Vehicle Pull
One request for vehicle data for one (make, model year): one Chrome API response, or one extract from the internal vehicle DB.
- **v3:** one row in `bronze.raw_vehicle` (`pull_id`).
- **Status:** Confirmed (V3-D06)

### SRC-11 Chrome API
The external vehicle data service, and the primary source of vehicle configurations.
- **Also called:** **ADS** (AutoData Solutions) throughout accy_v2.
- **Previous versions:** `accy_v2/model_lookup/chrome_api/service.py` (`ADSService`), field mapping in `accy_v2/model_lookup/configs/ads_field_mapping.json`.
- **v3:** `bronze.raw_vehicle` rows with `source = chrome_api`.
- **Status:** Confirmed

### SRC-12 Internal Vehicle DB
The company's own vehicle list. It is sometimes ahead of Chrome: it can contain new vehicles Chrome doesn't have yet.
- **Previous versions:** `accy_v2/model_lookup/db/db_vehicle_models.csv`. accy_v2 appended Chrome results to the same file, so in v2 it is a mix of both sources.
- **v3:** `bronze.raw_vehicle` rows with `source = internal_db`.
- **Status:** Confirmed

### SRC-13 Watermark
The last pull per (source, make, model year), with its hash. Decides what an incremental pull asks for and whether its result changed.
- **v3:** `ops.watermark`.
- **Status:** Proposed

### SRC-14 OEM-Calculated Value
A value the OEM's file computes from other values, for the OEM's own presentation: installed price, weekly payment, yearly rate, a labour-rate input cell.
- **Business meaning:** not a source fact. Kept in bronze for audit, never carried to silver.
- **Examples:** Hyundai `Weekly Payment`, `Yearly Rate`; Mitsubishi and Honda `Installed Price` / `Install Price`.
- **Status:** Confirmed (V3-D10)

---

## Vehicles (VEH)

### VEH-01 Make
The brand of the vehicle: the name its manufacturer (OEM) sells it under. For example Hyundai, Genesis, Kia, Mazda, Mitsubishi, Honda, Volkswagen.
- **Business meaning:** the vehicle side works by make. Chrome pulls, the vehicle catalogue, the vocabulary scope and the vehicle key are all per make.
- **Also called:** brand; `Manufacturer` (vehicle DB, upper case, `HYUNDAI`); division (Chrome).
- **v3:** `make` (canonical value from the vocabulary, Title Case).
- **Relationship:** an OEM sells under one or more makes. Hyundai → Hyundai, Genesis.
- **Not to be confused with:** [SRC-01 OEM](#src-01-oem), the manufacturer that supplies the data.
- **Status:** Confirmed

### VEH-02 Model
The vehicle nameplate within a make, as sold, for example Santa Fe, CR-V, Outlander PHEV, Sorento Hybrid.
- **Business meaning:** the level at which OEMs publish accessory sheets, and the first part of every match key.
- **Also called:** `Model`, `CarLineCode` (Mazda, a code: `MX30`), `model`, `Model Name`.
- **Previous versions:** `ModelName` (accy_v2 intermediate schema, vehicle DB), `model_name` (onboarding framework).
- **v3:** `model` (as the source states it) and `model_canonical` (vocabulary-normalized).
- **To confirm:** whether a powertrain variant is its own model or a model plus an attribute. Kia's catalogue has `Sorento Hybrid` as a model name (Kia R-16 alias `Sorento HEV` → `Sorento Hybrid`), while Mitsubishi has `Outlander` and `Outlander PHEV` as separate sheets. The vocabulary must pick one rule per make (V3-Q11).
- **Status:** Confirmed (concept); To confirm (variant rule)

### VEH-03 Model Year
The year the manufacturer assigns to a vehicle version. Not the calendar year it's sold in.
- **Also called:** `Model Year`, `ModelYear`, `Year`, `MY` (Honda `26MY`).
- **Previous versions:** `ModelYear` (accy_v2), `model_year` (onboarding framework).
- **v3:** `model_year` (integer).
- **Status:** Confirmed

### VEH-04 Trim
The named level of equipment within a model and model year, for example Preferred, Urban, Calligraphy, EX-L, GT-Line.
- **Business meaning:** OEMs state fitment by trim (Hyundai, Kia, Mitsubishi, Honda), so trim is part of the match.
- **Also called:** `Trim 1…Trim 8` (Hyundai, Kia), trim column headers (Mitsubishi, Honda), `TrimName` (vehicle DB), `trim` (Chrome).
- **Previous versions:** `trim_level` (onboarding framework), `TrimName` (vehicle DB).
- **v3:** `trim` (as stated) and `trim_canonical`.
- **Note:** a trim written with a package (Kia `Land AWD GT-Line Pkg`) is a valid trim (Kia R-17).
- **Not to be confused with:** [VEH-05 Vehicle Package](#veh-05-vehicle-package).
- **Status:** Confirmed

### VEH-05 Vehicle Package
A group of factory options ordered on a vehicle, for example Technology package or Black Edition.
- **v3:** `package` attribute on `silver.vehicle` / `gold.vehicle_catalogue`, canonical values from the vocabulary.
- **Previous versions:** **`Package` in `db_vehicle_models.csv` does not hold this.** Since 2026-07-27 it holds the Chrome style ID (`ads_field_mapping.json`, note 1). See [VEH-08](#veh-08-style-id).
- **Not to be confused with:** [ACC-03 Accessory Package](#acc-03-accessory-package-kit), which is a bundle of accessories.
- **Status:** Confirmed

### VEH-06 Vehicle Configuration
One orderable version of a vehicle in one model year: model, trim, powertrain, drivetrain, engine, body and options fixed. One Chrome style, or one internal DB record that Chrome doesn't have.
- **Business meaning:** the most detailed description of a vehicle; one row of the vehicle catalogue. Matching runs on configurations, then returns their SKUs.
- **Also called:** style (Chrome), vehicle.
- **Example:** Kia 2020 Sportage LX and LX Anniversary are two configurations that share one model number, so one SKU.
- **v3:** one row per configuration in `gold.vehicle_catalogue`, keyed by `style_id` (Chrome) or the internal record ID.
- **Not to be confused with:** [VEH-16 Vehicle SKU](#veh-16-vehicle-sku-and-vehicle-key).
- **Status:** Confirmed by data (2026-12-24, [analysis](../planning/07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md#2-vehicle-identity))

### VEH-07 Model Number
The OEM's model code for a vehicle. How much it identifies depends on the make: a single SKU (Honda), a SKU within one year (Hyundai, Kia), or a group of SKUs that a package code or style completes (Mazda, Mitsubishi). See [03 §3](03_VEHICLE_SEMANTICS.md#3-vehicle-identity-per-make).
- **Business meaning:** the main component of the vehicle key the application uses. Accessories are delivered "per model number".
- **Also called:** `ModelNumber` (vehicle DB), `mfrModelCode` (Chrome), `TrimLevel` (Mazda accessory feed, which supplies it directly, for example `KVSB83AA00`), model code in a Honda 2025 sheet name (`RZ2H3SE`).
- **Rules:** not unique on its own for every make. Reused across years: Hyundai 61%, Kia 4% (before 2025), Honda 0%. Shared by several styles in one year: Mitsubishi 10%, Mazda 1%. A description can have several (Kia, 108 in 2025+). It is never padded or reformatted.
- **v3:** `model_number`, one component of `vehicle_key`.
- **Status:** Confirmed by data (2026-12-24). The earlier rule "unique within make and year" is withdrawn

### VEH-08 Style ID
Chrome's numeric identifier for a configuration.
- **Previous versions:** `id` in the Chrome response. accy_v2 writes it into the **`Package`** column of `db_vehicle_models.csv`, and `Style_ID` is left empty (see the sample rows).
- **v3:** `style_id`. Identifies a configuration in `gold.vehicle_catalogue`. It is part of the vehicle key only where the make's config says so (Mitsubishi). It is never stored in the same column as a package option code ([VEH-17](#veh-17-package-option-code)). Some vehicles have one, others (internal-only) don't. For Kia, identity stays description + model number (Kia R-18).
- **Status:** Confirmed

### VEH-09 Vehicle Description
The source's free-text name for a configuration, for example `Essential IVT` or `Sorento Hybrid EX AWD`.
- **Business meaning:** the raw material the vocabulary parses into attributes (Kia R-19).
- **Previous versions:** `Description` (vehicle DB), `name` (Chrome).
- **v3:** `description` on `silver.vehicle`.
- **Not to be confused with:** [ACC-06 Accessory Name / Description](#acc-06-accessory-name-and-description).
- **Status:** Confirmed

### VEH-10 Vehicle Attribute
A standardized property of a configuration: series, powertrain, drivetrain, engine, transmission, body style, seating, doors, package.
- **v3:** one column each on `silver.vehicle`, with values from the vocabulary ([../planning/02_VOCABULARY_LAYER.md §2.1](../planning/02_VOCABULARY_LAYER.md#21-the-vehicle-configuration-model)).
- **Previous versions:** semantic categories in accy_v2 (`POWERTRAIN_TYPE`, `TRIM_VARIANT`, `ENGINE_SPEC`, `BODY_STYLE`, `SEATING`) and `Drivetrain`, `PassDoors`, `engine_type` in the vehicle DB.
- **Status:** Proposed (the set of attributes)

### VEH-11 Offering
Which configurations exist for a make, model and model year: which trims, and which powertrains per trim.
- **Business meaning:** lets the accessories side check that what an OEM says a part fits actually exists.
- **v3:** derived from `gold.vehicle_catalogue`, stored as reference data.
- **Status:** Proposed

### VEH-12 Variant Label
A readable name for a configuration built from its standardized attributes in a fixed order (trim > edition > packages > engine > transmission > drivetrain > body). It is `Base` if none apply.
- **Previous versions:** VW MVP (`source_code/VW/ARCHITECTURE.md` §7.3).
- **v3:** a candidate column on `gold.vehicle_catalogue`.
- **Status:** Proposed

### VEH-13 Provisional Vehicle
A configuration known only from the internal vehicle DB, not (yet) from Chrome.
- **Business meaning:** usable, but less certain. It is replaced when Chrome publishes the same (make, model year, model number).
- **v3:** `provisional = true` on `gold.vehicle_catalogue`, `_provisional` on matched accessory rows.
- **Status:** Proposed

### VEH-14 Vehicle Catalogue
The merged, history-keeping list of all vehicle configurations. The source of truth for which vehicles exist in which year.
- **Previous versions:** `db_vehicle_models.csv`; VW `db/final/vehicles_<run_id>.csv`.
- **v3:** `gold.vehicle_catalogue`.
- **Status:** Confirmed

### VEH-15 Survivorship
The rules that decide which source's value is kept when Chrome and the internal DB describe the same configuration. Chrome wins when it has the vehicle.
- **v3:** config of the catalogue merge. `attribute_sources` records the winner per attribute.
- **Status:** Proposed

### VEH-16 Vehicle SKU and Vehicle Key
A **vehicle SKU** is a vehicle as the application identifies and sells it. Its **vehicle key** is built from `make`, `model_year`, `model_number` and, where the make needs them, `package_code` and `style_id`. The components are set per make.
- **Business meaning:** what a fitment points to. "Part X fits SKU Y." Several configurations can share one SKU.
- **Per make:** Honda, Hyundai, Genesis, Kia, VW: model number + year. Mazda: + package code. Mitsubishi: + style ID ([03 §3](03_VEHICLE_SEMANTICS.md#3-vehicle-identity-per-make)).
- **Previous versions:** v2 export columns `Model` + `Package` / `Style`; Kia catalogue line ("each catalogue line is one vehicle SKU", Kia R-18).
- **v3:** `vehicle_key` on `gold.vehicle_catalogue` and `gold.accessory_fitment`.
- **Status:** Confirmed by data (2026-12-24). Package option code and style ID are separate components (V3-D38)

### VEH-17 Package Option Code
The OEM's code for a package option ordered on a vehicle, for example Mazda `AA00`, `CC00`, `EP01`. Where the model number alone doesn't identify a SKU, it completes the vehicle key (Mazda).
- **Not to be confused with:** [VEH-08 Style ID](#veh-08-style-id), Chrome's identifier for a configuration. The two are always kept in separate columns. A vehicle can have either, both or neither. Also not [VEH-05 Vehicle Package](#veh-05-vehicle-package), the package's name as a vehicle attribute (`luxury`).
- **Previous versions:** the `Package` column of the v2 Mazda export. The v2 vehicle DB `Package` column held the **style ID** instead, the confusion v3 removes.
- **v3:** `package_code`.
- **Status:** Confirmed by data (2026-12-24), V3-D38

### VEH-18 Series
A named line of a model with its own styling or equipment, sold beside or across the regular trims, for example Hyundai `N Line` or Kia `X-Line`. Part of the vehicle configuration.
- **Business meaning:** a part can be meant for a whole series. Whether a file's series name means the whole series, a trim within it, or is really a trim or package name, differs by OEM.
- **v3:** `series` attribute on `silver.vehicle` and `gold.vehicle_catalogue`. Its fitment meaning per OEM is set at onboarding ([checklist §3, §7](../planning/08_OEM_ONBOARDING_CHECKLIST.md#3-part-to-vehicle-relationship)).
- **Previous versions:** not separated in v2. Hyundai's DB stores `N-Line` as a `TrimName`.
- **Status:** Confirmed as a configuration attribute (2026-12-24). Per-OEM classification To confirm at onboarding

---

## Accessories (ACC)

### ACC-01 Accessory
A product sold to be added to a vehicle after manufacture, for example floor mats, a roof rack or a remote starter. It is identified by its part number within an OEM.
- **Also called:** part, accessory item.
- **v3:** the subject of `silver.accessory_fitment` and `gold.accessory_fitment`.
- **Status:** Confirmed

### ACC-02 Part Number
The OEM's identifier for an accessory.
- **Rules:** read as text; never padded, trimmed, case-changed or reformatted. A value that breaks a rule is reported, not fixed (Kia R-01, R-01a; VW). Allowed characters per OEM are in config.
- **Also called:** `Part Number`, `PartNumber`, `Part #`, `Part`, `Material` (VW, a differently spaced form of the same number).
- **Previous versions:** `PartNumber` (accy_v2), `part_number` (onboarding framework, Kia).
- **v3:** `part_number`.
- **To confirm:** whether a part number is unique across makes of the same OEM (Hyundai / Genesis). v3 keys include `oem` either way (V3-Q12).
- **Status:** Confirmed

### ACC-03 Accessory Package (Kit)
A set of accessories sold together under one part number, for example Honda `23ACC-PRO-PK` Protection Package.
- **Business meaning:** **a single SKU** in this project (V3-D12). Its components are not exploded.
- **v3:** an ordinary accessory row.
- **Not to be confused with:** [VEH-05 Vehicle Package](#veh-05-vehicle-package) and [ACC-04 Bundle Code](#acc-04-bundle-code).
- **Status:** Confirmed

### ACC-04 Bundle Code
A marketing grouping that some OEMs put on accessories, for example Kia `PKG Code` = `Winter Ready Bundle`.
- **Also called:** `PKG Code` (Hyundai, Kia).
- **v3:** `bundle_code`, optional.
- **To confirm:** whether bundle codes are needed by the application at all (V3-Q13).
- **Status:** To confirm

### ACC-05 Component
A part listed as included in an accessory package.
- **Example:** Honda `Dependancies` / `Exclusions` columns.
- **v3:** out of scope (package = single SKU). Kept in bronze.
- **Status:** Confirmed (out of scope)

### ACC-06 Accessory Name and Description
Two kinds of text:
- **Accessory name:** the short label of the accessory, for example `Premium Folding Cargo Tray`.
- **Marketing description:** a longer selling text, where an OEM provides one.

Both come in English and French.
- **Also called:** name: `Accessory Description (EN/FR)` (Hyundai, Kia), `AccessoryName` (Mazda), `Item Name English/French` (Honda), `English/French Description` (Mitsubishi, VW). Description: `AdditionalDescriptionEn/Fr` (Mazda), `Description English/French` (Honda).
- **Previous versions:** accy_v2 maps the short name to `Description` / `Description_FR`, and doesn't carry the long text.
- **v3:** `accessory_name_en`, `accessory_name_fr` (required); `marketing_description_en`, `marketing_description_fr` (optional).
- **Rules:** never corrected (Kia R-12). A French value is required wherever its English counterpart is.
- **Status:** Proposed (the name / description split)

### ACC-07 Comment
Notes on an accessory's fit, installation or pricing, for example `NOT COMPATIBLE WITH GT 2.5T` or `Priced as a set of 4 wheels`.
- **Also called:** `Comments (EN/FR)`, `Comments/Notes (EN)`, `Commentaire / Remarques (FR)`, `Remarks` (Mitsubishi, English only), `RestrictionEn/Fr` (Mazda).
- **v3:** `comment_en`, `comment_fr`, optional per record (Kia R-15).
- **Status:** Confirmed

### ACC-08 Accessory Category
The top-level grouping of an accessory, for example Interior, Exterior, Electronics.
- **Also called:** `Accessory Category (EN/FR)` (Hyundai, Kia), `Category` (Mitsubishi), `Int or Ext` (VW). Honda marks categories as flag columns.
- **v3:** `category_en`, `category_fr`.
- **To confirm:** whether a common category list across OEMs is wanted (V3-Q14).
- **Status:** To confirm

### ACC-09 Accessory Group
The second-level grouping within a category, for example Cargo Compartment, Tow Hitch, Wheels.
- **Also called:** `Accessory Group (EN/FR)` (Hyundai, Kia), `categoryParentName` (VW).
- **v3:** `group_en`, `group_fr`.
- **Status:** To confirm (with ACC-08)

### ACC-10 Part Status
What an OEM says about where a part is in its life:

| Status | Meaning |
|---|---|
| `new` | Newly introduced |
| `outgoing` | Being discontinued |
| `sell_down` | Remaining stock being sold off |
| `in_development` | Not yet available. Kia `TBD` part numbers, `In development` comments (Kia R-09) |
| `removed` | Listed as removed (Hyundai `Removed P code` sheets) |

- **Also called:** `New Part SOS`, `Outgoing Part Flag`, `Sell Down Flag`, `New or Updated Part` (Hyundai, Kia), the `NEW` marker in Honda column A.
- **v3:** `part_status` ([CL-11](08_CODE_LISTS.md#cl-11-part_status)).
- **To confirm:** what `SOS` stands for (likely start of sale), and whether removed / outgoing parts are published to the application (V3-Q15).
- **Status:** To confirm

---

## Pricing and labour (PRC)

### PRC-01 MSRP
The manufacturer's suggested retail price of the accessory, excluding installation.
- **Also called:** `MSRP` (Hyundai, Mazda), `MSRP $` (Mitsubishi), `Suggested Base Retail Price` (Kia), `List Price` (Honda 2026), `Price` (Honda 2025).
- **Previous versions:** `MSRP` (accy_v2), `Price` in the v2 Excel output. `accy_v2/oems/hyundai/config/schemas/downstream.yaml` describes it as "USD".
- **v3:** `msrp`, with `currency`.
- **Trap:** the header `Suggested Base Retail Price` means different things per OEM:
  - **Hyundai:** it's a calculated installed price. Row 3 of the 2026-02 `Master` sheet: MSRP 302.70 + 0 h × 136.95 = 302.70. It is an OEM-calculated value and stays in bronze.
  - **Kia:** it's the only retail price column, so it's taken as MSRP.

  Header resolution must therefore be configured per OEM for this name, never globally.
- **To confirm:**
  - that Kia `Suggested Base Retail Price` and Honda `List Price` / `Price` are MSRP;
  - that the currency is CAD. All sources are Canadian (provinces, French, Hyundai Canada); the v2 "USD" label looks wrong (V3-Q16).
- **Status:** Confirmed (concept); To confirm (mappings, currency)

### PRC-02 Dealer Net
The price the dealer pays the OEM for the accessory.
- **Also called:** `DNET` (Hyundai), `Dealer Cost` (Kia), `DNP $` (Mitsubishi), `Dealer Net` (Honda 2026), `Cost` (Honda 2025).
- **Previous versions:** `DNET` (accy_v2), `dealer_cost` (onboarding framework, Kia).
- **v3:** `dealer_net`, sensitivity `internal`.
- **To confirm:** that all five are the same concept (V3-Q17).
- **Status:** To confirm

### PRC-03 Labour Hours
The time the OEM suggests for installing the accessory, in hours.
- **Also called:**
  - `Suggested Labour Hours` (Hyundai, Kia);
  - `StandardInstallTime` (Mazda);
  - `Install Time` (Mitsubishi);
  - `FRT` (Honda, likely Flat Rate Time);
  - `Hours` (Honda 2025);
  - `Labour in hours` and `laborTime` (VW, where `laborTime` = hours × 100, e.g. 160 = 1.6 h).
- **Previous versions:** `LaborHours` (accy_v2), `labour_hours` (onboarding framework, Kia).
- **v3:** `labour_hours` (decimal hours).
- **To confirm:** Honda `FRT` meaning, and VW `laborTime` units (V3-Q18).
- **Status:** Confirmed (concept)

### PRC-04 Labour Rate
The hourly rate a dealer charges for installation, per province.
- **Business meaning:** provided by Honda only. Stored as history, so the application can calculate installed price.
- **Also called:** `Current Labor Rates` table in Honda `SELECT PROVINCE` sheets.
- **Previous versions:** `LaborRate` (accy_v2 optional column, from Hyundai and Mitsubishi rate input cells).
- **v3:** `silver.labour_rate`, `gold.labour_rate`. NULL where the OEM doesn't provide it.
- **Not to be confused with:** the single rate input cells in Hyundai and Mitsubishi files, which are [SRC-14 OEM-Calculated Values](#src-14-oem-calculated-value) and not extracted (V3-D18).
- **Status:** Confirmed (V3-D16)

### PRC-05 Province
A Canadian province or territory a labour rate applies to: AB, BC, MB, NB, NL, NS, ON, PEI, QC, SK, YT.
- **v3:** `province` ([CL-12](08_CODE_LISTS.md#cl-12-province)).
- **Note:** Honda writes `PEI`; the ISO code is `PE`. v3 keeps the source code and maps through the code list.
- **Status:** Confirmed

### PRC-06 Labour Rate History
Every batch of labour rates ever published, with the date each rate took effect (`effective_from`). The valid batch holds the current rates. Earlier batches give the rate on any past date.
- **Previous name:** labour rate ledger (one row per rate period, `effective_from` / `effective_to`), replaced by append-only batches on 2026-12-24.
- **v3:** `gold.labour_rate` ([PIP-17](#pip-17-history-append-only-batches)).
- **Status:** Confirmed (V3-D16, V3-D33)

### PRC-07 Installed Price
MSRP plus labour hours × labour rate.
- **v3:** **not calculated here.** The application calculates it. OEM-provided installed prices stay in bronze.
- **Status:** Confirmed (V3-D17)

### PRC-08 Residual Value
A value some OEMs attach to an accessory for leasing or finance.
- **Also called:** `PartResidualVal` (Mazda), `Residual-ized $` (Honda).
- **v3:** not carried to silver for now.
- **To confirm:** meaning and whether it's needed (V3-Q19).
- **Status:** To confirm

---

## Fitment and matching (FIT)

### FIT-01 Fitment Statement
What an OEM's file says an accessory fits: a model, a model year or year range, and a set of trims, or directly a model number (Mazda).
- **Business meaning:** a claim by the OEM, still in the OEM's words.
- **Forms:** trim slots (Hyundai, Kia), trim matrix with markers (Mitsubishi, Honda 2026), one sheet per trim (Honda 2025), model + year only (VW), SKU (Mazda). See [04 §4](04_ACCESSORY_SEMANTICS.md#4-fitment-statements-and-fitment-scope).
- **v3:** one row per stated fitment (part × model × year × trim slot) in `silver.accessory_fitment`, with its [scope](#fit-13-fitment-scope).
- **Status:** Confirmed

### FIT-02 Applicability
The part of a fitment statement that says which trims an accessory applies to.
- **Previous versions:** "applicability columns" (accy_v2 trim columns, `orphaned_record_rule`).
- **Status:** Confirmed

### FIT-03 Fitment Marker
A symbol in a trim matrix cell saying whether an accessory applies to that trim: `•`, `X`, `S`, `E`, `T`, `N/A`.
- **v3:** [CL-09](08_CODE_LISTS.md#cl-09-fitment_marker).
- **Status:** Confirmed

### FIT-04 Fitment
A resolved fitment: one accessory on one vehicle configuration (model number) in one model year.
- **Business meaning:** what the application serves. "Part X fits model number Y in year Z."
- **v3:** one row in `gold.accessory_fitment`.
- **Not to be confused with:** [FIT-01 Fitment Statement](#fit-01-fitment-statement), which is the OEM's claim before matching.
- **Status:** Confirmed

### FIT-05 Model Number Attachment
Resolving a fitment statement row to the model number(s) of the matching configurations. Also called **matching** or **lookup**.
- **v3:** a join on canonical values ([../planning/01_ARCHITECTURE.md §5](../planning/01_ARCHITECTURE.md#5-matching-accessories-to-vehicles-model-number-attachment)). Skipped for OEMs that supply model numbers (Mazda), whose numbers are only verified.
- **Previous versions:** accy_v2 step 4.5, a keyword-scored search (`accy_v2/model_lookup/search_engine.py`). VW: a unique-key lookup on `(make, model, submodel, year)`.
- **Status:** Confirmed

### FIT-06 Match Key
The canonical values a fitment row is matched on: (make, model, model year, trim [, attributes]).
- **Example:** VW `volkswagen|golf|gti|2024`.
- **Status:** Proposed (exact attribute list per make)

### FIT-07 Match Outcome
The result of matching one fitment row: `matched`, `ambiguous` or `unmatched`.
- **v3:** [CL-06](08_CODE_LISTS.md#cl-06-match_outcome).
- **Status:** Proposed

### FIT-08 Orphaned Record
An accessory record that is attached to **no vehicle** in its applicability: no trim in any trim column, or no trim marked in the matrix.
- **Previous versions:** `orphaned_record_rule` (accy_v2; corrected 2026-11-24).
- **v3:** quarantine reason `orphaned_record`, unless the OEM's blank-trim setting says otherwise ([FIT-10](#fit-10-blank-trim-meaning)).
- **Not to be confused with:** [FIT-09 Missing Model Number](#fit-09-missing-model-number).
- **Status:** Confirmed

### FIT-09 Missing Model Number
A fitment row whose model, year and trim are stated, but no catalogue configuration matched.
- **Previous versions:** `model_number_lookup_rule` (accy_v2).
- **v3:** match outcome `unmatched`, with a reason code, sent to the review queue.
- **Status:** Confirmed

### FIT-10 Blank-Trim Meaning
A per-OEM decision on what a record with no trims means: `data_issue` (orphaned record) or `all_trims_of_model` (expand to every trim, tagged `trims_assumed_all`).
- **Previous versions:** Kia R-08 (Kia: `data_issue`).
- **v3:** OEM config, [CL-10](08_CODE_LISTS.md#cl-10-blank_trims_mean).
- **Status:** Confirmed

### FIT-11 Coverage
The two-way comparison of accessories and catalogue within the years in scope:
- catalogue vehicles with no accessories (information, not an issue: the catalogue can be ahead of the accessory file);
- accessories that match no vehicle.
- **Previous versions:** Kia R-21.
- **Status:** Confirmed

### FIT-12 Review Queue
The list of items waiting for a person to decide: matching problems (one item per match key, not per part), and Chrome changes to vehicles already in gold, which apply only after approval.
- **v3:** `ops.review_queue` ([06 §8](06_DATA_DICTIONARY.md#9-review-queue-opsreview_queue)).
- **Previous versions:** VW review CSV, one flag per missed key.
- **Status:** Proposed

### FIT-13 Fitment Scope
How narrow a fitment statement is: the narrowest part to vehicle relationship it names. `model_year` (all trims), `trim` (trim family), `series`, `powertrain` (fuel type), `attribute` (drivetrain, seating, body, engine), `package`, `sku` ([04 §4.2](04_ACCESSORY_SEMANTICS.md#42-the-part-to-vehicle-relationship)).
- **Business meaning:** parts usually fit a whole trim family. Scope records when a statement is narrower, so it resolves to the right SKUs and nothing more.
- **Measured:** 60–87% of part-model-years fit the whole model-year, 5–40% whole trims, 0–8% only some vehicles of a trim ([analysis §3](../planning/07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md#3-fitment-scope)).
- **v3:** `fitment_scope` on `silver.accessory_fitment` ([CL-19](08_CODE_LISTS.md#cl-19-fitment_scope)). How each OEM writes each relationship, and what a general trim means, is set at onboarding ([checklist §3](../planning/08_OEM_ONBOARDING_CHECKLIST.md#3-part-to-vehicle-relationship)).
- **Status:** Confirmed (2026-12-24, V3-D37)

---

## Data quality (DQ)

### DQ-01 DQ Rule
A check on data, with a severity, defined in config.
- **v3:** [07](07_BUSINESS_RULES.md), results in `ops.issue` (`kind = dq`).
- **Status:** Confirmed

### DQ-02 Severity
How a rule's failure is handled: `warn`, `quarantine` or `block`.
- **Previous versions:** VW used `fatal`, `error`, `warning`, `info` (`source_code/VW/ARCHITECTURE.md` §8.2). accy_v2 used sheet-level `FATAL` plus row warnings.
- **v3:** [CL-04](08_CODE_LISTS.md#cl-04-severity), with the VW equivalents.
- **Status:** Confirmed

### DQ-03 Quarantine
Where a rejected row is kept, with its source reference, the step and rule that rejected it, and the reason. Nothing is dropped silently (Kia G-01).
- **v3:** `ops.quarantine`.
- **Status:** Confirmed

### DQ-04 Row Flag
A `warn`-level rule that a row passed with a remark. The row continues, and the flag travels with it.
- **v3:** `_dq_flags` on silver rows.
- **Status:** Proposed

### DQ-05 Layout Drift
A reader-layout surprise: a value not at its expected position (found by the keyword scan), or a header nobody mapped.
- **v3:** `ops.issue` (`kind = layout_drift`), `ops.header_map`.
- **Status:** Confirmed

### DQ-06 Data Drift
A change between two deliveries of the same OEM beyond a configured threshold: row count, null rate, models missing, parts removed.
- **v3:** `ops.publish.delivery_comparison`, `ops.issue` (`kind = profile_drift`), thresholds in `metadata.yaml`.
- **Status:** Proposed

### DQ-07 Reconciliation
The check that no row went missing between layers: rows in × explode factor = rows out + rows quarantined.
- **Status:** Confirmed

### DQ-08 Human-Verified Fact
A fact a person confirmed and recorded in config, with reason, who and when. For example "this vehicle was never offered in 2026", or "no parts expected until a date". It changes how a flag is handled, never deletes it.
- **Previous versions:** VW `vehicles/<model>.yaml` (`never_offered`, `no_parts_expected`; `source_code/VW/ARCHITECTURE.md` §8.3).
- **v3:** carried forward as the resolution mechanism for the review queue.
- **Status:** Proposed

### DQ-09 Essential Column
A column every record must have a value in, checked in order of importance (part number, then descriptions, then numbers).
- **Previous versions:** Kia G-04, G-05; `required` in accy_v2 `upstream.yaml`.
- **v3:** `nullable: false` in the silver contract.
- **Status:** Confirmed

### DQ-10 Incomplete Record
A record with a blank essential column that couldn't be filled by the fill rules. Quarantined.
- **Previous versions:** Kia R-04.
- **Status:** Confirmed

### DQ-11 Duplicate Record
Rows identical on the business key (and, for exact copies, on every column). Removed at each key step. The removal is logged.
- **Previous versions:** Kia R-11, R-18; VW (90% of rows were exact copies).
- **Status:** Confirmed

---

## Pipeline and platform (PIP)

### PIP-01 Landing
The layer of original files.
- **Status:** Confirmed

### PIP-02 Bronze
The layer of captured source content, stored whole as JSON with no parsing: `bronze.raw_sheet` and `bronze.raw_vehicle`.
- **Status:** Confirmed (V3-D06)

### PIP-03 Silver
The layer of standard-shape data. One canonical schema per entity across all sources: typed, cleaned, exploded, vocabulary-normalized.
- **Status:** Confirmed

### PIP-04 Gold
The layer of complete, contract-bound data products that the API serves.
- **Status:** Confirmed

### PIP-05 Run
One execution of a pipeline stage: capture, accessory, labour_rate, vehicle or publish.
- **v3:** `ops.run`, [CL-03](08_CODE_LISTS.md#cl-03-run_type).
- **Status:** Confirmed

### PIP-06 Step
A small, reusable, registered transformation function. Configured by parameters, wrapped by the engine.
- **Previous versions:** accy_v2 fixed step methods (`step1_validation` … `step5_output`); VW helper functions `(df, spec, ctx, step)`.
- **Status:** Confirmed (V3-D05)

### PIP-07 Recipe
The ordered list of steps for one OEM template, in config.
- **Status:** Confirmed (V3-D05)

### PIP-08 Vocabulary
The shared rules that normalize vehicle text for both pipelines: canonical values, aliases, expansions, corrections, splits, classifications.
- **Previous versions:** accy_v2 `accy_v2/model_lookup/configs/<make>/translator.yaml`, `classification.yaml`, `standardization.yaml`; Kia R-16 alias tables.
- **v3:** `v3/vocabulary/`, [../planning/02_VOCABULARY_LAYER.md](../planning/02_VOCABULARY_LAYER.md).
- **Status:** Confirmed (V3-D19)

### PIP-09 Canonical Value
The one agreed spelling of a value (`hybrid`, `Calligraphy`). Every source spelling maps to it.
- **Status:** Confirmed

### PIP-10 Alias
A source spelling and the canonical value it maps to, for example `GTL` → `GT-Line`, `HEV` → `hybrid`. The source value is kept next to the canonical one.
- **Previous versions:** Kia R-16, accy_v2 translator.
- **Status:** Confirmed

### PIP-11 Contract
The versioned definition of a silver or gold table: grain, business key, columns, types, owner, freshness, sensitivity.
- **v3:** `v3/contracts/<layer>/<table>.yaml`, written from [06](06_DATA_DICTIONARY.md).
- **Status:** Confirmed (V3-D24)

### PIP-12 Publish
Writing a new version of a gold table: to staging, then blocking checks, then an atomic swap.
- **v3:** `ops.publish`.
- **Status:** Confirmed

### PIP-13 Business Key
The columns that identify one business entity across deliveries, from the contract.
- **Status:** Confirmed

### PIP-14 Source Key
The identifier of one source row, stable across runs: hash of (file, sheet, row) or of (pull, record).
- **Status:** Proposed

### PIP-15 Year Window
The range of model years a pipeline works on, set per pipeline in config.
- **Example:** VW accessories: current year − 2.
- **Previous versions:** VW `pipeline.yaml` (`source_code/VW/ARCHITECTURE.md` §8.1); accy_v2 `valid_year_range`.
- **Status:** Proposed

### PIP-16 Data Product
A gold table with a named owner, a contract, a freshness expectation and consumers: `gold.accessory_fitment`, `gold.vehicle_catalogue`, `gold.labour_rate`.
- **Status:** Confirmed

### PIP-17 History (append-only batches)
Every gold table is append-only. Each ingestion appends one **batch** per batch unit (table × OEM × model) with its `publish_id`. After its checks pass, the batch is promoted to `valid`, and that unit's previous valid batch becomes `invalid`. The API reads only valid batches. Nothing is updated row by row and nothing is deleted, so every past state is kept, and a rollback makes an earlier batch valid again. No SCD2.
- **Where the label lives:** on the batch (`ops.publish.status`), which every row references through `_publish_id`. The served view shows it per row as `_is_valid`. Promoting or rolling back is then one change, never an update of old rows.
- **Status:** Confirmed for every gold table (2026-12-24, V3-D33)

### PIP-18 Config Snapshot
The exact config, vocabulary and contract versions a run used, stored so the run can be reproduced.
- **v3:** `ops.run.config` and `ops.run.config_hashes`.
- **Status:** Proposed
