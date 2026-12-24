# 01 — v3 Architecture

**Status:** Draft, for review
**Updated:** 2026-12-24
**Links:** [vocabulary layer](02_VOCABULARY_LAYER.md) · [source layouts](03_SOURCE_LAYOUT_INVENTORY.md) · [decisions](04_DECISIONS.md) · [metadata](05_METADATA.md) · [glossary](../semantics/01_GLOSSARY.md) · [data dictionary](../semantics/06_DATA_DICTIONARY.md)
**Summary:** Two pipelines (vehicle catalogue, accessories) move data through four layers stored as tables. Each OEM pipeline is a config file listing reusable steps from one shared library. Both pipelines normalize vehicle text with the same vocabulary, so accessory-to-vehicle matching is a join on equal values. The core runs as plain Python on Fabric and can move to another platform without a rewrite.

## 1. Layers

```
                  LANDING             BRONZE                                    SILVER                         GOLD
SOURCES           original files      captured whole, as JSON                   standard shape                 complete, served by API

OEM Excel/CSV ──► landing_zone/ ────► bronze.raw_sheet ──(role: labour_rate)──► silver.labour_rate ──────────► gold.labour_rate        
                  + file registry     one row per sheet ──(role: accessory)───► silver.accessory_fitment ────► gold.accessory_fitment
                                                                                                               ▲ attach model numbers (join)
Chrome API ─────────────────────────► bronze.raw_vehicle ─(source: chrome)────► silver.vehicle ──────────────► gold.vehicle_catalogue
Internal vehicle DB ────────────────► one row per pull ───(source: internal)──┘ (both sources)

                 shared by both pipelines:  VOCABULARY LAYER (one set of normalization rules)
                 alongside every layer:     quarantine.*  ·  ops.*  (runs, metrics, DQ, lineage)
```

| Layer | Guarantee | Not its job |
|---|---|---|
| **Landing** | The original file exactly as the OEM sent it, dated by arrival and registered in the file manager DB (hash, OEM, arrival date). A change in data arrives as a new file | Parsing |
| **Bronze** | Two tables, one per pipeline. Every sheet of a landing file, and every Chrome or internal DB pull, is stored whole as JSON, with no parsing. Bronze never fails because of a layout | Cleaning or interpreting values |
| **Silver** | One canonical schema per entity across every OEM and source: only the columns the project needs, typed, cleaned, exploded, vocabulary-normalized | Joining accessories to vehicles |
| **Gold** | Accessories resolved to model numbers. One merged vehicle catalogue. The labour rate history. Contract-bound: this is what the API serves | Any OEM-specific logic |

**Quarantine** keeps every rejected row with a reason code and the step that rejected it. **ops** holds the run records (section 9).

## 2. Bronze: two tables, everything captured whole

Bronze has **one table per pipeline**. Both store source content whole, as JSON, with no parsing:

| Table | Pipeline | One row = | Sources |
|---|---|---|---|
| `bronze.raw_sheet` | Accessories | one sheet of one landing file | OEM Excel and CSV files |
| `bronze.raw_vehicle` | Vehicle catalogue | one pull: a Chrome API response, or an internal DB extract | Chrome API, internal vehicle DB |

Nothing is stored between bronze and silver. Turning a captured sheet into rows is the first step of every bronze → silver run (2.3).

### 2.1 `bronze.raw_sheet` (accessories)

OEM files don't share a structure (see [03](03_SOURCE_LAYOUT_INVENTORY.md)). The header row, the model and year cells and the data range all sit in different places. So the capture makes **no layout decision**: every sheet of every file is stored as Excel lays it out, hidden sheets included.

Columns and the `data` JSON format: [data dictionary §3.1, §3.3](../semantics/06_DATA_DICTIONARY.md#31-bronzeraw_sheet).

Example: one Honda file gives one row per sheet.

| file_id | sheet | hidden | sheet_role | data |
|---|---|---|---|---|
| F-0412 | 26MY_ACCORD_DATA | true | accessory | `{"cells": [[…], [null, "Model Name", "Accord"], …]}` |
| F-0412 | SELECT PROVINCE | false | labour_rate | `{"cells": [["Select Province:", "YT"], …, [null, "AB", 171], …]}` |
| F-0412 | 26MY_ACCORD_APP_EN | false | unused | `{"cells": [...]}` |

- **All sheets are loaded.** That's cheap (2.4), and a sheet nobody used before is already in bronze when it's needed.
- **`sheet_role` selects what each run reads.** The accessory run reads `sheet_role = 'accessory'`, the labour-rate run reads `sheet_role = 'labour_rate'`. A wrong role is fixed in the config and the rows are re-tagged. Nothing is captured again.
- **A grid, not records.** Records need a header, and the header isn't known at capture. The position in `cells` is the cell address, so lineage reaches the exact cell.
- **Values as captured, with types.** Each cell keeps the value Excel saved (number, text, date, boolean). A type tag is stored only for cells that aren't plain text or numbers, so the JSON stays small. Silver decides how to convert.
- **Used range only.** Trailing empty rows and columns are trimmed. The VW master reports 15,922 columns but holds 10.
- **CSV files** are captured the same way, as one grid with `sheet` empty.

OEM-calculated values (installed price, weekly payment, labour-rate inputs used by the OEM's own formulas) stay in bronze. Silver never picks them up.

### 2.2 `bronze.raw_vehicle` (vehicle catalogue)

Chrome and the internal vehicle DB share one table. Both are pulled per (make, model year), so the two sources line up and each pull can be compared with the previous one.

Columns: [data dictionary §3.2](../semantics/06_DATA_DICTIONARY.md#32-bronzeraw_vehicle). `ops.watermark` keeps the last pull per (source, make, model year).

- **`source` selects the transform recipe.** Chrome and internal DB data differ, so each has its own recipe. Both write to one silver table, `silver.vehicle`, which keeps `source` as a column. The merge into the gold catalogue is in section 4.
- Size: a Chrome response is a few MB, smaller than the accessory files, so it raises no memory or storage concern.

### 2.3 From bronze to records: the reader layout

Every accessory or labour-rate run starts by reading its sheets from `bronze.raw_sheet` and turning each grid into rows, in memory:

```
bronze.raw_sheet (sheet_role = accessory)
   └─► reader layout   JSON grid → rows with header, context (model, year…) and source reference (file_id, sheet, source_row)
        └─► recipe      resolve headers → fix shape → conform
             ├─► silver
             └─► quarantine (rejected rows + source reference + reason)
```

- **Why the rows aren't stored:** rebuilding them from JSON takes a fraction of a second per sheet (2.4). Every record carries its `file_id`, `sheet` and `source_row` into silver and gold, and rejected rows go to quarantine with the same reference. A stored copy would add nothing, and it would have to be kept in sync with the reader-layout version.
- **For debugging,** a run can write its parsed rows to the run report on request.
- **Why not SQL or dbt views for this step:** views handle JSON well when it's already records with named keys. These grids are positional and differ per OEM. The reader has to find the header by keyword, fall back from position to scanning, fill merged cells and unpivot marker matrices. That is plain to write and test in Python, and awkward and fragile in SQL. Views stay where they fit: over silver and gold for the API, and over `bronze.raw_vehicle` for inspecting Chrome responses.

All layout knowledge lives in a **reader layout** config per OEM template (Honda 2025 and Honda 2026 are two templates). It sets the sheet roles, the labels that locate each value, the keywords that locate the header row, and which placeholder texts count as empty:

```yaml
template: honda_2026
file_match:  { ext: [xlsm, xlsx], signature_sheet: ".*_DATA$" }
sheet_roles:                       # sets bronze.raw_sheet.sheet_role; any other sheet is "unused"
  accessory:   ".*_DATA$"
  labour_rate: "^SELECT PROVINCE$"
accessory:
  context:
    model:      { right_of: "Model Name",       scan_rows: 10 }
    model_year: { right_of: "Model Year",       scan_rows: 10 }
    published:  { right_of: "Publication Date", scan_rows: 10 }
  header:      { row_containing: ["Part Number", "Dealer Net"], scan_rows: 20 }
  null_tokens: ["NULL", "(blank)", "N/A", ""]
labour_rate:
  table:    { below: "Current Labor Rates", scan_rows: 15 }
  key:      province
  value:    rate
  optional: true
```

**Found by label, not by position** (V3-D08). Each value is read next to the label that names it, and the header row is the row that holds its required keywords, within a scan window. An inserted row or a moved block doesn't break the read. A position is configured only for a value that has no label. When a label is found somewhere other than in the previous delivery, the reader logs a layout-drift issue, so a template change is visible right away. A required label that isn't found blocks that sheet.

### 2.4 Measured size and cost

Measured on the real files (2026-12-23), each workbook converted to JSON grids:

| Workbook | Sheets | JSON, all sheets | Largest sheet | Peak memory | Time |
|---|---|---|---|---|---|
| Mazda feed (xlsx) | 1 | 7.1 MB | 13,939 × 16 | 40 MB | 3.7 s |
| Kia application chart | 15 | 5.0 MB | 27,375 × 6 | 331 MB | 26 s |
| Hyundai MAF Feb 2026 | 5 | 3.5 MB | 4,543 × 33 | 12 MB | 5.7 s |
| Mitsubishi guide Feb 2026 | 13 | 0.4 MB | 161 × 12 | 13 MB | 1.7 s |
| Honda CR-V 2026 (xlsm) | 8 | 0.15 MB | 168 × 44 | 5 MB | 0.8 s |
| VW MY26 master | 8 | 0.07 MB | 194 × 10 | 12 MB | 1.3 s |

- **Memory:** not a concern. The largest sheet is 7 MB of JSON. The exception is a sheet with formatting far past its data: Kia's peak of 331 MB and 26 s comes from walking a large empty formatted area, though its JSON is only 5 MB.
- **Compute:** opening Excel is the expensive part, and it happens once, at capture. Every later run reads JSON, which takes a fraction of a second per sheet. No Spark needed.
- **Storage:** a full delivery from every OEM is about 20 MB of JSON. A monthly cadence gives roughly 250 MB a year before Delta compression.

### 2.5 Risks and how they are handled

| Risk | Handling |
|---|---|
| A sheet with formatting far past its data (Kia, VW) | Capture streams row by row, trims trailing empties, and stops at a size limit per sheet. A sheet that reaches the limit is flagged in `ops`. A per-OEM list can skip sheets known to be useless |
| Formula cells with no saved value (files written by a script without recalculation read as empty) | Capture counts them and writes a warning to `capture_warnings` and `ops` |
| Merged cells hold their value only in the top-left cell | `merged` ranges are kept in `data`. A `fill_merged` step handles them |
| SQL query layers may limit or cut off long text. The current limit on the Fabric Lakehouse SQL endpoint is not verified | The `data` column is read by the pipeline through Python (Delta), never through the SQL endpoint. People query the other bronze columns, silver and the run reports. To verify: V3-Q08 |
| Bronze holds business data the project doesn't use (for example Kia `Dealer Cost`, `MOS`, `Rolling 12`, internal notes) | Bronze access is restricted. Silver carries only the needed columns. Bronze has a retention period (V3-Q09) |
| Content is stored twice (file in landing, JSON in bronze) | Not significant at about 250 MB a year |

### 2.6 Labour rates (Honda today, any OEM later)

- Labour rates are extracted **only if the file provides them** (`optional: true`). If an OEM doesn't supply them, nothing is stored, and the rate reads as NULL downstream.
- They run as their **own run** (`run_type = labour_rate`) over the `bronze.raw_sheet` rows with `sheet_role = 'labour_rate'`, so they can be refreshed or replayed without reprocessing accessories or reopening the files.
- `silver.labour_rate` and `gold.labour_rate` columns: [data dictionary §6, §7.3](../semantics/06_DATA_DICTIONARY.md#6-silverlabour_rate).
- `gold.labour_rate` is append-only like every gold table (§6). The valid batch holds the current rates, and earlier batches answer "what was the rate for an Accord in ON on a given date" (V3-D33).
- One rate table per file, so per model. The May 2026 Honda delivery already has two different rate tables (see [03 §3](03_SOURCE_LAYOUT_INVENTORY.md#3-honda-labour-rates)). A DQ warning flags files in the same delivery whose rates differ.
- No price is calculated here. Gold carries `msrp`, `dealer_net` and `labour_hours` per part, plus the current labour rates. Installed price is calculated by the application.
- Mitsubishi and Hyundai labour-rate inputs are not extracted.

## 3. Bronze to silver: three stages per OEM

After the reader layout has turned the sheet grid into rows (2.3):

```
bronze.raw_sheet ─► reader layout ─► ① resolve headers ─► ② fix the shape ─► ③ conform values ─► silver (canonical schema)
```

1. **Resolve headers.** OEM header → canonical column, by exact match on a per-OEM alias list after normalizing case, spaces and punctuation (V3-D07). Fuzzy matching only *suggests* a column for an unknown header, in the drift report, for a person to add as an alias. It never maps one by itself. A required column with no match blocks the file. Only columns the project needs are mapped. Everything else is left in bronze.
2. **Fix the shape.** Only the steps the OEM needs: `expand_year_span`, `unpivot_columns` (Trim 1–8), `unpivot_marker_matrix` (trims as column headers with markers such as `•` or `X`), `split_and_explode`, `fill_down`.
3. **Conform values.** Types, number parsing, text cleaning, part-number format rules (never padded), vocabulary normalization of model, trim and other vehicle attributes ([02](02_VOCABULARY_LAYER.md)), DQ rules.

The result for every OEM is the canonical grain: **one row = one stated fitment**, meaning part × model × year × one trim slot or matrix column, as the OEM states it, normalized, with its fitment scope ([04 §4](../semantics/04_ACCESSORY_SEMANTICS.md#4-fitment-statements-and-fitment-scope)). Packages and kits are single SKUs.

**Silver is rebuilt in full on every run** (V3-D30). A run reads the current bronze set for that OEM and writes its silver rows again. A vocabulary or recipe change takes effect on the next run, with no replay procedure. Only capture is incremental.

## 4. Vehicle catalogue pipeline

- **Chrome API (primary).** Pulled by (manufacturer, model year) windows. Each response is one row in `bronze.raw_vehicle` (`source = chrome_api`) with a hash, and unchanged pulls are skipped. `ops.watermark` records what was pulled and when. Re-pulling past years to catch Chrome corrections is allowed. How often is still to be decided (V3-Q02).
- **Internal vehicle DB.** Extracted per (manufacturer, model year) into the same table (`source = internal_db`). It has its own transform recipe and writes to the same silver table, `silver.vehicle`, with `source` kept as a column.
- **Silver (`silver.vehicle`, both sources).** Descriptions parsed and exploded into attributes (trim, powertrain, drivetrain, body, package, seating…) with the same vocabulary layer the accessories pipeline uses.
- **Identity.** One catalogue row per vehicle configuration: a Chrome style, or an internal record Chrome doesn't have. Each carries its **vehicle key**, the SKU the application uses. The key's components are set per make, because a model number means different things at different makes ([03 §3](../semantics/03_VEHICLE_SEMANTICS.md#3-vehicle-identity-per-make)).
- **Gold merge (survivorship rules, in config):**
  - If Chrome has the vehicle, the Chrome record wins.
  - If only the internal DB has it, that record goes in with `source = internal_db`, `provisional = true`.
  - When Chrome later adds the vehicle, it replaces the internal record, and the replacement is logged.
- **Changes need approval** (V3-D29). New vehicles go in on the next publish. A Chrome change to a vehicle already in gold (an attribute, the model number, or a removal) goes to the review queue with old and new values, and is applied only once a person approves it.
- **History.** Append-only batches, as every gold table (§6).

## 5. Matching accessories to vehicles (model number attachment)

Because both sides are normalized by one vocabulary, matching is a **join on equal canonical values**. A statement resolves to the vehicle SKUs that satisfy every constraint it names: trim, series, fuel type, other attribute, package option or SKU. What a general trim means and how duplicates are handled are set per OEM at onboarding (the fitment rule, [04 §4.4](../semantics/04_ACCESSORY_SEMANTICS.md#44-resolving-a-statement-to-vehicles); [onboarding checklist](08_OEM_ONBOARDING_CHECKLIST.md)). The scored text search that accy_v2 uses is not part of this design.

| Outcome | Where it goes |
|---|---|
| matched (one or more SKUs) | gold |
| a trim-slot token the vocabulary can't classify, or a general trim at an OEM set to `review` | review queue |
| unmatched (no SKU) | review queue, with a reason code |

- Matching runs on every publish against the current catalogue. When the catalogue gains a vehicle, previously unmatched parts match on the next run without a new OEM file.
- **An OEM that supplies model numbers (Mazda) skips attachment.** Its model numbers are only checked against the catalogue. A fallback attachment for files that arrive without model numbers is planned but out of scope for now.

## 6. Gold and serving

The two pipelines publish separately: accessory fitment and labour rates per OEM, the vehicle catalogue per OEM. Every gold table follows the same pattern.

**Append, check, promote (V3-D33).** Gold is append-only. Nothing is updated row by row and nothing is deleted.

```
ingestion ─► for each batch unit (table × OEM × model), append its rows as one batch (status: staged)
        └─► blocking checks on that batch
              ├─ fail ─► batch rejected and sent to review. The API keeps serving that unit's previous valid batch
              └─ pass ─► batch promoted: valid. That unit's previous valid batch becomes invalid
rollback ─► oem an earlier batch valid again (one change in ops.publish)
```

- **The label lives on the batch.** The status (`staged`, `valid`, `invalid`, `rejected`; [CL-17](../semantics/08_CODE_LISTS.md#cl-17-publish_status)) is kept once per batch in `ops.publish`, and every row carries its batch's `_publish_id`. Promoting or rolling back changes one record, never old rows. The served view shows the label per row as `_is_valid`.
- **History comes free.** Every batch stays in the table, so any past state can be read, compared or restored. No SCD2 and no separate history tables.
- **Ingestion and batch unit (V3-D42).** An ingestion is one file, or a group of files submitted together. Honda can send a list of per-model files as one ingestion or each file on its own, and both work the same way. Every ingestion splits into **batch units** of table × OEM × model, and each unit is checked and promoted on its own. So one model with a blocking issue is rejected and reviewed, while the other models in the same ingestion go live. This holds for Honda's per-model files and for the other OEMs' full files alike. An OEM that wants all-or-nothing can set `batch_unit: oem`. The catalogue's unit is make × model year, its pull window.
- **Per OEM, isolated (V3-D28).** One valid batch per unit. A failure for one OEM or model leaves every other unit as it was. One run per OEM at a time.
- **Read path (V3-D35).** The API reads the views `gold.v_<table>` through the SQL endpoint. They return only rows of valid batches. A batch counts as promoted only once the SQL endpoint shows it, because the endpoint syncs from Delta with a delay.
- **What a batch contains.** Exactly what the ingestion delivered for that unit: whatever comes in is what is processed and served. Nothing is carried over from earlier batches of the unit. Parts or models absent from a new delivery are not tracked; that is out of scope for now (V3-D43). Issues in the delivered data go to review. A vehicle newly in the catalogue picks up its parts on the next run.
- **Vehicle catalogue.** Same pattern. Its batches include only the Chrome changes a person has approved (V3-D29).
- **Contracts:** the served views are versioned (`gold.v1_accessory_fitment`, …). A breaking change means a new version, and the old one stays until the API has moved. (Design review S6 proposes versioning in the API only. Not decided.)
- **Storage:** bronze, silver and gold in Delta tables, gold read through the SQL endpoint. Gold is partitioned by OEM and batch, so the views read only the valid partitions.

## 7. The step engine

A **step** is a small, pure, registered Python function. It receives a dataframe plus validated parameters, and returns the dataframe, any rejected rows and its metrics:

```python
@step("unpivot_columns")
def unpivot_columns(df, *, columns: list[str], into: str, drop_blank: bool = True) -> StepResult:
    ...
```

A **recipe** (one YAML per OEM template) lists the steps in order. One OEM may need `unpivot_columns` and `cast`; another needs neither.

The **engine** does the plumbing once, for every step:
- parameter validation before the run starts;
- timing and row counts;
- quarantine of rejected rows;
- lineage and audit columns.

Steps contain no logging or I/O code.

| Step group | Examples |
|---|---|
| capture / read | `capture_workbook`, `capture_csv`, `assign_sheet_roles` (to `bronze.raw_sheet`), `capture_vehicle_pull` (to `bronze.raw_vehicle`), `read_layout` (grid → rows), `extract_context`, `detect_header_row`, `merge_header_rows`, `extract_lookup_table` |
| headers | `resolve_headers` (keywords + fuzzy), `drift_check` |
| shape | `expand_year_span`, `expand_year_range`, `unpivot_columns`, `unpivot_marker_matrix`, `split_and_explode`, `fill_down`, `dedupe_union_sheets` |
| conform | `cast`, `parse_number`, `parse_bool`, `clean_text`, `part_number_format`, `normalize_vocabulary`, `dedupe` |
| validate | `not_null`, `allowed_values`, `pattern`, `unique`, `threshold` |
| match | `attach_model_numbers`, `verify_model_numbers` |

**OEM-only logic** is allowed in `oems/<oem>/steps.py` and registered with the same decorator. When a second OEM needs it, it moves to the shared library.

**What this fixes from accy_v2:** every OEM subclassing a fixed eight-method skeleton (4,663 lines of OEM step code, the Hyundai and Hyundai/Genesis steps 1–4 being identical copies, numbered insertions like step 3.5 and 4.5), and config converted back into a legacy dict before use.

## 8. Platform independence (Fabric now)

| Concern | Core (platform-free) | Fabric adapter | Elsewhere |
|---|---|---|---|
| Compute | Python + Polars / DuckDB | Fabric Python notebooks (no Spark: volumes are small) | CLI, container, function |
| Storage | Delta tables | OneLake Lakehouse | local folder, ADLS / S3, Databricks |
| Gold serving | SQL views | SQL endpoint or Fabric SQL Database | Postgres, SQL Server, Azure SQL |
| Orchestration | `run(pipeline, stage)` entry point | Fabric Data Pipelines | cron, Airflow, Prefect |
| Secrets | `get_secret(name)` | Key Vault | environment variables |

Rule: no Fabric-specific calls (`notebookutils`, OneLake paths) inside the core. Every pipeline must run end to end on a laptop against local Delta / DuckDB. That local run is also the test environment.

## 9. Governance and observability

The full metadata design is in [05_METADATA.md](05_METADATA.md). In short:

- **Metadata is declared in config and written by the engine.** `metadata.yaml` lists the audit columns per layer and the `ops` records per run. Each table has a contract. A write that can't fill a required field fails, so metadata is always complete.
- **Lineage to the cell.** Any accessory gold row traces back through silver to its cell in `bronze.raw_sheet` and its landing file. `ops.header_map` records which OEM column each canonical column came from. Any vehicle row traces back to its pull in `bronze.raw_vehicle`.
- **ops tables (seven):** `run` (with its resolved config and versions), `step`, `issue` (DQ, drift, capture warnings), `quarantine`, `header_map`, `publish`, `watermark`, plus the `review_queue`. Columns: [data dictionary §9–10](../semantics/06_DATA_DICTIONARY.md#10-ops-tables).
- **DQ severities:** `warn` (log, continue), `quarantine` (row removed with a reason), `block` (gold publish stops).
- **Reconciliation:** every source row the reader produced ends in silver, in quarantine, or dropped with a reason. A row left over fails the run.
- **Delivery comparison:** each batch reports what changed against the unit's previous valid batch (parts added, prices and labour changed, columns moved), for information. Missing parts or models are not checked (V3-D43).
- **Without a dashboard:** each run writes a run report built from the `ops` tables. Alerts go out on blocked runs, layout drift, drift thresholds, missed deliveries and match-rate drops. The application's admin screens can read `ops.*` through the API later.
- **Reproducible runs:** config, vocabulary and contracts live in git. Each run stores its fully resolved config and the content hash of every config file on `ops.run`. Rows carry only their run ID and source reference (V3-D31).

## 10. Proposed code layout

```
v3/
  engine/       runner, step registry, StepResult, context, quarantine, lineage
  steps/        read/ headers/ shape/ conform/ validate/ match/
  vocabulary/   global/ makes/<make>/            (see 02)
  adapters/     storage, secrets, chrome_api, file_manager
  contracts/    silver and gold table contracts (versioned)
  metadata.yaml audit columns, ops records, drift thresholds (see 05)
  oems/<oem>/   reader layouts, recipes, [steps.py]
  vehicles/     chrome.yaml, internal_db.yaml
  planning/     this folder
```

## 11. Build order

1. Engine, adapters, ops tables, contract loader. Runs locally.
2. Vocabulary layer and vehicle catalogue pipeline. Matching depends on both.
3. Accessories pipeline with Kia (`Accy List`) as the pilot. VW, then the v2 OEMs, each compared row by row against its current output before the switch.
4. Labour rates (Honda), as their own run.
