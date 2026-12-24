# 06 — Data Dictionary

**Status:** Draft, for review
**Updated:** 2026-12-24
**Links:** [glossary](01_GLOSSARY.md) · [code lists](08_CODE_LISTS.md) · [metadata](../planning/05_METADATA.md) · [architecture](../planning/01_ARCHITECTURE.md)
**Summary:** **The one place where every column of every v3 table is defined**: file registry, bronze, silver, gold, history, review queue and ops. Other documents link here and don't repeat columns. When the contracts (`v3/contracts/`) exist, this page is generated from them, and they become the single source (V3-D34).

Column legend:
- **Null:** `N` = never empty, `Y` = may be empty.
- **Term:** the glossary ID, which holds the business definition.
- **Sens.:** sensitivity, `pub` / `int` / `res` ([CL-13](08_CODE_LISTS.md#cl-13-sensitivity)). `pub` is the default and is left blank.

## 1. Identifiers

| ID | Identifies | Created by | Format / example |
|---|---|---|---|
| `batch_id` | One delivery: the files an OEM sent together | file manager DB, at upload | `B-2026-05-04-HONDA` |
| `file_id` | One landing file | file manager DB, at upload | `F-0412` |
| `pull_id` | One Chrome or internal DB pull (make × model year) | vehicle capture | `P-CHROME-HONDA-2026-20261223T0300` |
| `run_id` | One pipeline execution | engine | `R-20261223-0001` |
| `step_run_id` | One step inside a run | engine | `R-20261223-0001.07` |
| `publish_id` | One gold batch: the rows of one batch unit (table × OEM × model) from one ingestion | engine, at publish | `G-ACC-HONDA-CRV-20261223-01` |
| `_source_key` | One source row, stable across runs | engine | `hash(file_id, sheet, source_row)`, or `hash(pull_id, source_record)` |
| `vehicle_key` | One vehicle SKU | engine, from the make's configured components | `make`, `model_year`, `model_number`, plus `package_code` and / or `style_id` where the make needs them ([VEH-16](01_GLOSSARY.md#veh-16-vehicle-sku-and-vehicle-key)) |

## 2. File registry

One row per landing file. Grain: `file_id`.

| Column | Type | Null | Meaning | Term | Example |
|---|---|---|---|---|---|
| `file_id` | string | N | Landing file identifier | SRC-03 | `F-0412` |
| `batch_id` | string | N | Delivery the file belongs to | SRC-02 | `B-2026-05-04-HONDA` |
| `oem` | string | N | OEM (manufacturer), chosen at upload. One file can hold several makes of the OEM | SRC-01 | `honda` |
| `original_filename` | string | N | Name as uploaded | SRC-03 | `Accord.xlsm` |
| `stored_path` | string | N | Location in landing | SRC-03 | `landing_zone/honda/2026-05-04/Accord.xlsm` |
| `size_bytes` | int | N | File size | SRC-03 | 412 233 |
| `sha256` | string | N | Content hash | SRC-03 | — |
| `extension` | string | N | `xlsx`, `xlsm`, `csv` | SRC-03 | `xlsm` |
| `detected_format` | string | N | What the content actually is | SRC-03 | `xlsx` |
| `received_at` | timestamp | N | Arrival time | SRC-02 | 2026-05-04 09:12 |
| `uploaded_by` | string | N | Who uploaded | SRC-04 | — |
| `channel` | string | Y | How it arrived (email, portal, SFTP) | SRC-04 | `email` |
| `delivery_label` | string | Y | Human label | SRC-02 | `Honda May 2026` |
| `status` | code | N | File status | SRC-04 | `captured` ([CL-07](08_CODE_LISTS.md#cl-07-file_status)) |
| `duplicate_of` | string | Y | Same `sha256` as this file | SRC-04 | — |
| `detected_template` | string | Y | Template matched by content signature | SRC-05 | `honda_2026` |
| `content_check` | json | Y | Model / year found inside vs the upload details | SRC-04 | `{"model":"HR-V","expected":"CR-V","ok":false}` |
| `supersedes_file_id` | string | Y | Earlier file of the same scope this one replaces | SRC-04 | `F-0388` |

## 3. Bronze

### 3.1 `bronze.raw_sheet`

One row per sheet of a landing file. Grain: (`file_id`, `sheet`). Sensitivity: `res` (every sheet, including business data the project doesn't use).

| Column | Type | Null | Meaning | Term | Example |
|---|---|---|---|---|---|
| `file_id`, `batch_id`, `oem` | string | N | From the file registry | SRC-03 | |
| `sheet` | string | Y | Sheet name (empty for CSV) | SRC-06 | `26MY_ACCORD_DATA` |
| `sheet_index` | int | N | Position in the workbook | SRC-06 | 2 |
| `hidden` | bool | N | Sheet hidden in Excel | SRC-06 | true |
| `sheet_role` | code | N | Use of the sheet, set from the OEM config by sheet-name pattern | SRC-07 | `accessory` ([CL-01](08_CODE_LISTS.md#cl-01-sheet_role)) |
| `n_rows`, `n_cols` | int | N | Size after trimming trailing empty rows and columns | SRC-06 | 106, 45 |
| `data` | json | N | The sheet as a cell grid (3.3) | PIP-02 | |
| `data_hash` | string | N | Hash of `data`; finds sheets unchanged since the previous delivery | PIP-02 | — |
| `capture_warnings` | json | Y | Capture problems | DQ-05 | `["formula_without_value: 3"]` |

Plus the bronze audit columns (section 8).

### 3.2 `bronze.raw_vehicle`

One row per vehicle pull. Grain: `pull_id`.

| Column | Type | Null | Meaning | Term | Example |
|---|---|---|---|---|---|
| `pull_id` | string | N | Pull identifier | SRC-10 | `P-CHROME-HONDA-2026-…` |
| `source` | code | N | `chrome_api`, `internal_db`; selects the transform recipe | SRC-11, SRC-12 | [CL-02](08_CODE_LISTS.md#cl-02-source) |
| `make`, `model_year` | string, int | N | Pull window | VEH-01, VEH-03 | Honda, 2026 |
| `request` | json | N | What was asked: Chrome endpoint and parameters, or the DB query | SRC-10 | |
| `data` | json | N | Chrome: the response as received. Internal DB: the rows as JSON records with the DB's column names | PIP-02 | |
| `record_count` | int | N | Vehicles in the pull | SRC-10 | 42 |
| `data_hash` | string | N | Hash of `data`; an unchanged pull is skipped | SRC-13 | |
| `pulled_at` | timestamp | N | When the pull ran | SRC-10 | |
| `api_version`, `http_status`, `response_bytes`, `latency_ms`, `retries` | string, int | Y | Chrome calls only | SRC-11 | |
| `source_snapshot_at` | timestamp | Y | Internal DB: when the extract was taken | SRC-12 | |

Plus the bronze audit columns (section 8).

### 3.3 The `data` JSON of `bronze.raw_sheet`

```json
{ "used_range": "A1:AS106",
  "merged": ["M5:R5"],
  "cells": [[null, "1", "2", "3"],
            [null, "Model Name", "Accord", null]],
  "types": { "R3C3": "date" } }
```

- `cells`: the grid as Excel saved it. Its position is the cell address, so lineage reaches the exact cell.
- `merged`: merged ranges. The value sits in the top-left cell only.
- `types`: a tag only for cells that aren't plain text or numbers (dates, booleans), so the JSON stays small.
- CSV files are one grid with `sheet` empty.

## 4. `silver.accessory_fitment`

One row per **stated fitment**: part × model × model year × one trim slot or matrix column, as the OEM states it, normalized. Rows are identified by `_source_key` + `_seq`. The business key is checked in gold, not here.

| Column | Type | Null | Meaning | Term | Sens. | Example |
|---|---|---|---|---|---|---|
| `oem` | string | N | OEM (manufacturer) | SRC-01 | | `hyundai` |
| `make` | string | N | Brand of the vehicle | VEH-01 | | Genesis |
| `part_number` | string | N | OEM part number, never changed | ACC-02 | | `S8H12AP000` |
| `accessory_name_en` | string | N | Short name, English | ACC-06 | | Premium Folding Cargo Tray |
| `accessory_name_fr` | string | N | Short name, French | ACC-06 | | Plateau de chargement pliable |
| `marketing_description_en` / `_fr` | string | Y | Long selling text | ACC-06 | | |
| `comment_en` / `_fr` | string | Y | Fit / install notes | ACC-07 | | NOT COMPATIBLE WITH GT 2.5T |
| `category_en` / `_fr` | string | Y | OEM category | ACC-08 | | Interior / INTÉRIEUR |
| `group_en` / `_fr` | string | Y | OEM group | ACC-09 | | Cargo Compartment |
| `bundle_code` | string | Y | Marketing bundle | ACC-04 | | Winter Ready Bundle |
| `model` | string | N | Model as the source states it | VEH-02 | | Palisade |
| `model_canonical` | string | N | Vocabulary-normalized model | VEH-02, PIP-09 | | Palisade |
| `model_year` | int | N | One model year (spans expanded) | VEH-03 | | 2024 |
| `trim` | string | Y | Trim slot as stated (empty for scope `model_year`) | VEH-04 | | Calli HEV |
| `trim_canonical` | string | Y | Normalized trim | VEH-04 | | Calligraphy |
| `vehicle_attributes` | json | Y | Constraints stated with the trim: series, powertrain, other attributes, package | VEH-10, VEH-05 | | `{"powertrain":"hybrid"}` |
| `fitment_scope` | code | N | Narrowest relationship the statement names | FIT-13 | | `powertrain` ([CL-19](08_CODE_LISTS.md#cl-19-fitment_scope)) |
| `model_number`, `package_code` | string | Y | Only when the OEM states the SKU (Mazda) | VEH-07, VEH-17 | | `KVSB83`, `AA00` |
| `unknown_tokens` | json | Y | Trim-slot words the vocabulary couldn't classify | PIP-08 | | `["night"]` |
| `fitment_marker` | code | Y | Matrix marker the row came from | FIT-03 | | `•` ([CL-09](08_CODE_LISTS.md#cl-09-fitment_marker)) |
| `trims_assumed_all` | bool | N | Row from a blank trim read as `all_trims_of_model` | FIT-10 | | false |
| `msrp` | decimal(10,2) | Y | Suggested retail price | PRC-01 | | 302.70 |
| `dealer_net` | decimal(10,2) | Y | Dealer price | PRC-02 | int | 207.11 |
| `labour_hours` | decimal(5,2) | Y | Install time, hours | PRC-03 | | 0.50 |
| `currency` | code | N | Currency of the prices | PRC-01 | | `CAD` (To confirm) |
| `part_status` | code | N | Life stage | ACC-10 | | `outgoing` ([CL-11](08_CODE_LISTS.md#cl-11-part_status)) |
| `published` | date | Y | Publication date stated in the file | SRC-09 | | 2026-04-15 |

Plus the silver audit columns (section 8).

**Required core** (`N` above) per [04 §7](04_ACCESSORY_SEMANTICS.md#7-common-and-oem-specific). `msrp` and `labour_hours` are `Y` until V3-Q22 is answered (VW has no MSRP).

## 5. `silver.vehicle`

One row per source record per pull: one Chrome style, or one internal DB row. Rows are identified by `_source_key`.

| Column | Type | Null | Meaning | Term | Example |
|---|---|---|---|---|---|
| `source` | code | N | `chrome_api` / `internal_db` | SRC-11, SRC-12 | `chrome_api` |
| `make` | string | N | Brand of the vehicle (canonical) | VEH-01 | Hyundai |
| `model`, `model_canonical` | string | N | Model, as given and normalized | VEH-02 | Elantra |
| `model_year` | int | N | Model year | VEH-03 | 2026 |
| `model_number` | string | N | OEM model code | VEH-07 | `ELCS4V2BES00` |
| `package_code` | string | Y | Package option code, where the OEM has them | VEH-17 | Mazda `AA00` |
| `vehicle_key` | string | N | The SKU this record belongs to | VEH-16 | |
| `style_id` | string | Y | Chrome style ID | VEH-08 | 481251 |
| `description` | string | N | Source text | VEH-09 | Essential IVT |
| `trim`, `trim_canonical` | string | Y | Trim | VEH-04 | Essential |
| `series`, `powertrain`, `drivetrain`, `engine`, `transmission`, `body_style`, `doors`, `seating`, `package` | code / int | Y | Attributes (vocabulary values) | VEH-18, VEH-10, VEH-05 | —, gas, fwd, 2.0l, ivt, sedan, 4, —, — |
| `unknown_tokens` | json | Y | Description words the vocabulary didn't recognize | PIP-08 | `["sel"]` |

Plus the silver audit columns (section 8).

## 6. `silver.labour_rate`

One row per (`oem`, `model_canonical`, `model_year`, `province`, `file_id`).

| Column | Type | Null | Meaning | Term | Example |
|---|---|---|---|---|---|
| `oem`, `make` | string | N | OEM and brand | SRC-01, VEH-01 | honda, Honda |
| `model_canonical`, `model_year` | string, int | N | The model the file is for | VEH-02, VEH-03 | Accord, 2026 |
| `province` | code | N | Province | PRC-05 | `ON` ([CL-12](08_CODE_LISTS.md#cl-12-province)) |
| `rate` | decimal(7,2) | N | Hourly labour rate | PRC-04 | 160.00 |
| `currency` | code | N | | PRC-04 | `CAD` |
| `published` | date | Y | Publication date of the file | SRC-09 | 2026-04-15 |
| `effective_from` | date | N | Delivery date (To confirm: delivery or publication date, V3-Q24) | PRC-06 | 2026-05-04 |

Plus the silver audit columns (section 8).

## 7. Gold

Every gold table is **append-only** ([PIP-17](01_GLOSSARY.md#pip-17-history-append-only-batches), V3-D33):
- each ingestion appends one batch per **batch unit** (table × OEM × model; vehicle catalogue: make × model year), with its `_publish_id`;
- the batch's status in `ops.publish` (`staged`, `valid`, `invalid`, `rejected`; [CL-17](08_CODE_LISTS.md#cl-17-publish_status)) says whether it is served;
- the API reads the view `gold.v_<table>`, which returns only rows of valid batches and shows `_is_valid`.

Nothing is updated or deleted, so the table is its own history. No SCD2 columns, no separate history tables.

### 7.1 `gold.accessory_fitment`

One row per part × vehicle SKU per batch. Key within a batch: (`oem`, `part_number`, `vehicle_key`).

| Column | Type | Null | Meaning | Term | Sens. |
|---|---|---|---|---|---|
| `oem`, `make`, `part_number` | string | N | As in silver | SRC-01, VEH-01, ACC-02 | |
| `vehicle_key` | string | N | The SKU fitted | VEH-16 | |
| `model_number`, `model_year` | string, int | N | Key components, for the application | VEH-07, VEH-03 | |
| `package_code`, `style_id` | string | Y | Key components where the OEM needs them; otherwise informative | VEH-17, VEH-08 | |
| `model_canonical`, `trim_canonical` | string | N, Y | Context for display and filtering | VEH-02, VEH-04 | |
| `accessory_name_en` / `_fr`, `marketing_description_en` / `_fr`, `comment_en` / `_fr`, `category_*`, `group_*`, `bundle_code` | string | as silver | Text | ACC-04..09 | |
| `msrp`, `labour_hours`, `currency` | decimal, code | as silver | Price and time | PRC-01, PRC-03 | |
| `dealer_net` | decimal | Y | Dealer price | PRC-02 | int |
| `part_status` | code | N | Life stage | ACC-10 | |
| `match_method` | code | N | How the SKU was attached | FIT-05 ([CL-05](08_CODE_LISTS.md#cl-05-match_method)) | |
| `provisional` | bool | N | The fitted vehicle is internal-only | VEH-13 | |

Plus the gold audit columns (section 8).

### 7.2 `gold.vehicle_catalogue`

One row per vehicle configuration. Key: `style_id`, or the internal record ID for a provisional vehicle. Several rows can share a `vehicle_key`. Append-only batches, like every gold table.

| Column | Type | Null | Meaning | Term |
|---|---|---|---|---|
| `configuration_id` | string | N | `style_id`, or the internal record ID | VEH-06 |
| `vehicle_key`, `make`, `model_year`, `model_number` | | N | The SKU and its components | VEH-16, VEH-01, VEH-03, VEH-07 |
| `package_code`, `style_id` | string | Y | Package option code and Chrome style ID, kept apart. Internal-only vehicles have no style ID | VEH-17, VEH-08 |
| `model_canonical`, `trim_canonical`, attributes (as `silver.vehicle`) | | N, Y | Configuration | VEH-02, VEH-04, VEH-10 |
| `description` | string | N | Description from the winning source | VEH-09 |
| `variant_label` | string | Y | Readable label (Proposed) | VEH-12 |
| `source` | code | N | Source of the current version | SRC-11, SRC-12 |
| `provisional` | bool | N | Internal DB only | VEH-13 |
| `attribute_sources` | json | N | Winning source per attribute | VEH-15 |

Plus the gold audit columns (section 8).

### 7.3 `gold.labour_rate`

One row per (`oem`, `model_canonical`, `model_year`, `province`) per batch. The valid batch holds the current rates. Earlier batches hold past rates.

| Column | Type | Null | Meaning | Term |
|---|---|---|---|---|
| `oem`, `make`, `model_canonical`, `model_year`, `province` | | N | What the rate applies to | PRC-04, PRC-05 |
| `rate`, `currency` | decimal, code | N | Hourly rate | PRC-04 |
| `effective_from` | date | N | When this rate took effect (V3-Q24) | PRC-06 |
| `source_file_id` | string | N | File the rate was read from | SRC-03 |

Plus the gold audit columns (section 8).

## 8. Audit columns

Defined once and added by the engine. **Rows say where they came from. The run says how they were made:** template, layout, recipe, vocabulary, contract and code versions are recorded on `ops.run`, not repeated on rows (V3-D31).

| Column | Layers | Meaning | Term |
|---|---|---|---|
| `_run_id` | all | Run that wrote the row. Leads to every version used | PIP-05 |
| `_loaded_at` | all | Write time | — |
| `_source_key` | silver | Stable ID of the source row | PIP-14 |
| `_file_id`, `_sheet`, `_source_row` | silver (accessories, labour rates) | Position in `bronze.raw_sheet` | SRC-03, SRC-06 |
| `_pull_id`, `_source_record` | silver (vehicles) | Pull and record position in `bronze.raw_vehicle` | SRC-10 |
| `_seq` | silver (accessories) | Number of the row among those exploded from one source row | FIT-01 |
| `_dq_flags` | silver | `warn`-level rules that flagged the row | DQ-04 |
| `_publish_id` | gold | Batch the row belongs to | PIP-12 |
| `_is_valid` | gold views | The row's batch is the valid one. Read from `ops.publish`, not stored on the row | PIP-17 |
| `_source_keys` | gold | Silver rows behind the row | PIP-14 |

## 9. Review queue: `ops.review_queue`

One item per decision a person has to make.

| Column | Type | Null | Meaning | Term |
|---|---|---|---|---|
| `review_id` | string | N | Item ID | FIT-12 |
| `item_type` | code | N | `match` or `vehicle_change` | [CL-20](08_CODE_LISTS.md#cl-20-review_item_type) |
| `oem`, `make`, `model_canonical`, `model_year` | | N | What it concerns | FIT-06 |
| `subject` | json | N | `match`: the match key (trim, attributes, unknown tokens). `vehicle_change`: the `configuration_id` | FIT-06, VEH-06 |
| `reason_code` | code | N | Why | [CL-14](08_CODE_LISTS.md#cl-14-reason_code) |
| `details` | json | N | `match`: the checks with their results (as in the VW flag log). `vehicle_change`: old and new values | FIT-12 |
| `parts_affected` | int | Y | Accessories waiting on this item | FIT-12 |
| `status` | code | N | `open`, `resolved`, `accepted` (`rejected` for a vehicle change) | [CL-15](08_CODE_LISTS.md#cl-15-review_status) |
| `resolution` | string | Y | What was done: vocabulary rule, catalogue fix, human-verified fact, change approved | DQ-08 |
| `resolved_by`, `resolved_at` | string, timestamp | Y | Who and when | DQ-08 |
| `first_seen_run`, `last_seen_run` | string | N | Runs that raised it | PIP-05 |

## 10. ops tables

Seven tables (V3-D32). They are small and kept for good: bronze retention doesn't remove them.

### 10.1 `ops.run`: one row per run

| Column | Meaning |
|---|---|
| `run_id`, `run_type` | ID; `run_type` ([CL-03](08_CODE_LISTS.md#cl-03-run_type)) |
| `oem` | The OEM the run is for. One run per OEM at a time (V3-D28) |
| `trigger`, `started_by` | Schedule, upload or manual; who or what |
| `status`, `started_at`, `ended_at` | Outcome and timing |
| `code_version` | Git SHA of the engine |
| `config` | The fully resolved config as JSON: layout, recipe, vocabulary, contracts, metadata.yaml |
| `config_hashes` | Content hash per config file. These are the versions (no hand-typed version numbers) |
| `inputs` | The ingestion: `file_id`s (one file or a group) and `pull_id`s read, as JSON |
| `capture` | Capture runs: sheets per role, hidden sheets, cells, bytes, unchanged sheets, peak memory, as JSON |

### 10.2 `ops.step`: one row per step run

| Column | Meaning |
|---|---|
| `step_run_id`, `run_id`, `step`, `params` | Which step ran, with its resolved parameters |
| `rows_in`, `rows_out`, `rows_rejected` | Counts |
| `duration_ms`, `peak_memory_mb` | Cost |

### 10.3 `ops.issue`: one row per finding

DQ results, layout drift, capture warnings and profile drift, in one table.

| Column | Meaning |
|---|---|
| `run_id`, `step_run_id` | Where it was found |
| `kind` | [CL-21](08_CODE_LISTS.md#cl-21-issue_kind) |
| `rule` | Rule ID (`BR-…`), drift check or warning name |
| `severity` | [CL-04](08_CODE_LISTS.md#cl-04-severity) |
| `rows_hit`, `sample_source_keys` | Size, and examples to trace |
| `details` | JSON. Drift: expected and found position, method. Profile: previous and current value |

### 10.4 `ops.quarantine`: one row per rejected row

| Column | Meaning |
|---|---|
| `_source_key`, `run_id`, `step_run_id` | What and where |
| `rule`, `reason_code` | Why ([CL-14](08_CODE_LISTS.md#cl-14-reason_code)) |
| `row` | The row content as JSON |

### 10.5 `ops.header_map`: one row per canonical column per sheet

| Column | Meaning |
|---|---|
| `run_id`, `file_id`, `sheet` | Where |
| `canonical_column` | For example `part_number` |
| `source_header`, `source_column` | For example `Part Number / Kit Part Number`, column `B` |
| `match_method`, `match_score` | `alias`, or `suggested` with a score ([CL-16](08_CODE_LISTS.md#cl-16-header_match_method)) |
| `unmapped_headers` | Headers no canonical column claimed |

### 10.6 `ops.publish`: one row per batch (table × OEM × model)

| Column | Meaning |
|---|---|
| `publish_id`, `table`, `oem`, `batch_unit`, `run_id`, `contract_version` | IDs; `batch_unit` is the model (or make × model year for the catalogue) |
| `previous_publish_id` | The batch it replaces; compared against, and restored by a rollback |
| `promoted_at`, `invalidated_at` | When the batch became valid, and when a later batch replaced it |
| `rows_total`, `rows_new`, `rows_changed`, `rows_removed` | Diff against the previous publish ([CL-08](08_CODE_LISTS.md#cl-08-change_type)) |
| `match` | Accessories: matched, unmatched and review counts per model and year, as JSON |
| `delivery_comparison` | Parts added, values changed, columns moved, as JSON, for information. Missing parts are not tracked (V3-D43) |
| `blocking_checks` | Each check and its result. Publish only if all pass |
| `visible_check` | The API's SQL endpoint shows this `publish_id` (V3-D35) |
| `status` | [CL-17](08_CODE_LISTS.md#cl-17-publish_status) |

### 10.7 `ops.watermark`: one row per (source, make, model year)

| Column | Meaning |
|---|---|
| `source`, `make`, `model_year` | The pull window |
| `last_pull_id`, `last_pulled_at`, `last_hash` | What was pulled last |
