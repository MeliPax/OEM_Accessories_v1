# 001 — Kia Accessory Pipeline: Design

**Status:** Idea — approved (001-D1 – 001-D10, 2026-12-23)
**Updated:** 2026-12-23
**Next:** user approves the build plan [001_kia_pipeline.md](../plans/001_kia_pipeline.md)
**Links:** plan [001_kia_pipeline.md](../plans/001_kia_pipeline.md) · rules [KIA_DATA_RULES.md](../../KIA_DATA_RULES.md) · findings [notes_dump.md](../../finding/notes_dump.md) · reference system [VW ARCHITECTURE.md](../../../VW/ARCHITECTURE.md)
**Summary:** Kia gets the same two pipelines as VW (vehicles, then accessories). The main difference is that Kia parts are matched by trim, not only by model and year.

Numbers marked *(prototype)* come from a throwaway script run on the real files (April 2026 accessory file, Kia model catalogue) with the decisions recommended in section 8. They are the expected baseline for the build, not results of a finished pipeline.

## 1. Outcome

One command per pipeline, as for VW:

```
python run_ingest.py        catalogue CSV   -> db/final/vehicles_<run_id>.csv
python run_accessories.py   accessory Excel -> output/kia_accessories_<run_id>.xlsx + review, DQ and log files
```

The export has one sheet per accessory model name. Each row is one part on one vehicle in one year, with its Kia model number.

| Expected result, 2025+ *(prototype)*                                                                                 | Value                                       |
| ---------------------------------------------------------------------------------------------------------------------- | ------------------------------------------- |
| Accessory records read / in the 2025+ window                                                                           | 2,462 / 1,628                               |
| Records excluded as placeholder `TBD` part numbers / quarantined (comment TBD) / set aside whole: no labour hours after backfill, no trim, no French description | 5 / 1 / 210, 4, 1 |
| Records that continue: complete / partial | 1,406 / 1 (`CVF40AK020`: 3 of its 6 trims have hours) — 350 parts |
| Unique (model, year, trim) keys: total / found / missed                                                                | 153 / 137 / 16 (all 16 explained by a confirmed fact) |
| Export rows / sheets                                                                                                   | about 15,600 / 22                           |
| Vehicles in window / with no parts                                                                                     | 374 / 111 (108 of them are model year 2027) |

## 2. How similar are the two datasets?

The architecture carries over. The accessory file has a different shape, so most new code is in the accessory steps.

| Topic                      | VW                                                       | Kia                                                                                                                                                                     | Effect on the design                                                                             |
| -------------------------- | -------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| Vehicle source             | CSV; only `Description` describes the vehicle          | Same columns, same problem                                                                                                                                              | **Reuse** the description parser with a Kia vocabulary                                     |
| Vehicle key                | (model number, year) is unique                           | Each line is one vehicle SKU, identified by **description + model number**. Whole file listed twice; 2 more lines in the window differ only in `Style_ID`       | Remove repeats on description + model number before the key check (VW stops the run on a repeat) |
| Model numbers              | One per vehicle                                          | 108 descriptions (per year) in the window have two or three numbers, e.g. 14 characters (`7GW5YCZ7ZGG097`) and 17 (`7GW5YCZ7ZBS0GG097`). Each number is its own SKU | All are attached (001-D2, decided). Max 2 per line (old + new number, 2026-12-29); more than 2 is a DQ error (rules R-18)                                                               |
| Accessory layout           | Headers on row 2; one `year range` text; status column | Headers on row 1; separate from / to years; no status                                                                                                                   | Config, plus a simpler staging step                                                              |
| **What a part fits** | Model + years                                            | Model + years + **up to 8 trim columns**                                                                                                                          | **New:** trim expansion and a trim-level lookup key                                        |
| Part numbers               | Leading zeros lost, proven from `make&model`           | Intact when read as text                                                                                                                                                | VW's proof step isn't needed; format rules instead (R-01)                                        |
| Exact copies               | 90% of rows                                              | None today                                                                                                                                                              | Keep the step; it runs three times (R-11)                                                        |
| Labour                     | Time units ÷ 100                                        | Already hours                                                                                                                                                           | No conversion. 211 of 1,628 records are blank                                                    |
| Comments                   | HTML, pipes and private links                            | Plain text                                                                                                                                                              | VW's comment cleaning isn't needed (R-14)                                                        |
| French text                | None                                                     | Description, comments, category                                                                                                                                         | Carried through; French description is essential                                                 |
| Model names                | 1 alias (`GTI`)                                        | `PE`, `HEV`, `Hybrid`, `Plug-In Hybrid`, `Sortento`, `K4 (HB)`                                                                                              | Same alias mechanism, longer list                                                                |

## 3. Architecture

```
PIPELINE 1: VEHICLES
kia_models_catalogue.csv
  config ─► ingest ─► staging ─► year_window ─► dedupe ─► clean ─► parse ─► validate ─► verify ─► write
                                                                                                    │
                                              db/final/vehicles_<run_id>.csv  ◄─────────────────────┘
                                                              │
PIPELINE 2: ACCESSORIES (two stages, 001-D3b)                 │ lookup by (model, submodel, year, trim)
KIA <yyyymm> Accessories Application Chart.xlsx               ▼
  STAGE 1  load and clean (one row per record, whole file)
  config ─► ingest ─► staging ─► correct ─► dedupe ─► fix_years ─► tag_window ─► tbd ─► resolve_names ─► quality ─► trims
         ─► db/clean/accessory_records_<run_id>.csv
  STAGE 2  transform (one row per part, vehicle, trim, then year)
  expand_trims ─► fill ─► year_window ─► set_aside ─► expand_years ─► lookup ─► build_dict ─► coverage ─► verify ─► export
```

The VW principles stay: config drives behaviour, lookup instead of merge, every change logged, every problem a coded flag, never guess, nothing overwritten.

### Folder layout

```
source_code/KIA/
├── run_ingest.py, run_accessories.py, new_vehicle.py
├── config/      pipeline, accessories, models, categories, keywords, messages .yaml + vehicles/<model>.yaml (14)
├── pipeline/    the VW helper modules, plus two new ones (below)
├── db/  output/ same layout and file names as VW
├── tests/
└── planning/    this document, then plans/
```

### What is reused

| Module                                                                     | Kia                                                                                                 |
| -------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| `logging`, `storage`, `message` helpers                              | Copied as they are (only the `VW-` prefix of the vehicle id changes)                              |
| `clean`, `parse`, `validate`, `verify` helpers, `new_vehicle.py` | Copied; the behaviour comes from the config                                                         |
| `ingest`, `lookup`, `config` helpers                                 | Copied, then adapted: repeats removed before the key check, trim in the key, Kia accessory settings |
| `accessory_helpers`                                                      | Reading, dict, export and run flow adapted; part-number proof and units removed                     |
| `text_helpers`, `resolve_helpers`                                      | Not needed                                                                                          |
| **New** `record_helpers`                                           | Year swap, `TBD` condition, fill rule, incomplete records, column completeness                    |
| **New** `trim_helpers`                                             | Trim columns → clean list → one row per trim; trim text → standard trim                          |

## 4. Pipeline 1: vehicles, step by step

| Step          | What it does                                                                                                                                                           | Example                                                                              | Differs from VW                                                                                  |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------ |
| config        | Loads and validates every config file                                                                                                                                  | —                                                                                   | —                                                                                               |
| ingest        | Reads the CSV as text                                                                                                                                                  | 1,736 rows                                                                           | —                                                                                               |
| staging       | Keeps the source row and its row number                                                                                                                                | —                                                                                   | Key check moves to dedupe                                                                        |
| year_window   | Keeps 2025+                                                                                                                                                            | 752 rows                                                                             | Window is 2025, not 2020                                                                         |
| dedupe        | Keeps one line per **description + model number**, case ignored (R-18). The first line is kept; `Style_ID`, `Package` and the other columns are not compared | 752 → 374 vehicles (376 after exact copies; 2 more differ only in `Style_ID`)     | New. Afterwards a model number with more than one description or year is a DQ issue (none today) |
| clean         | Applies aliases, removes repeated words                                                                                                                                | `Sorento Hybrid EX HEV AWD` → `Sorento HEV EX AWD`; `Sortento` → `Sorento` | Kia aliases                                                                                      |
| parse         | Splits the description into model, submodel, trim, package, drivetrain, interior (R-19)                                                                                | see below                                                                            | `interior` is a new category, stored but never used for matching                               |
| validate      | Checks each vehicle against `vehicles/<model>.yaml`; flags unknown words                                                                                             | —                                                                                   | —                                                                                               |
| verify, write | Human-verified facts, then the vehicles file and the review queue                                                                                                      | 374 vehicles                                                                         | —                                                                                               |

```
EV9 Land AWD w/Prem Pkg              -> model EV9      | trim Land    | package Premium | drivetrain AWD
Sportage PHEV SX AWD (Black Int.)    -> model Sportage | submodel PHEV | trim SX | drivetrain AWD | interior Black
K4 (HB) GT-Line Turbo w/ Red Interior -> model K4      | submodel Hatchback | trim GT-Line Turbo | interior Red
```

Models in the window (14): Carnival, EV3, EV4, EV5, EV6, EV9, K4, Niro, PV5, Seltos, Sorento, Soul, Sportage, Telluride. Submodels: HEV and PHEV (Sorento, Sportage), HEV (Carnival), EV and PHEV (Niro), Hatchback (K4). A plain catalogue `Niro` is the hybrid, which the accessory file calls `Niro HEV`.

### Vehicle configuration (drafted 2026-12-22, waiting for review)

Model number attachment is driven by the config, as for VW. The files are in [config/](../../config/):

| File                           | What it holds                                                                                                                                                                                                                                                                             |
| ------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `models.yaml`                | 14 models; submodels HEV, PHEV (Sorento, Sportage), HEV (Carnival), EV, PHEV (Niro), Hatchback (K4); 5 aliases (`Sortento`, `Plug-in Hybrid`, `Hybrid`, `HB`, `Niro HEV`)                                                                                                       |
| `keywords.yaml`              | Trims, packages, seating, drivetrain, transmission, body style, plus metadata that's never matched (interior, exterior colour, battery range, `PE`). It reads both the catalogue descriptions and the accessory trim columns. Entries marked `001-D6` are the trim aliases to confirm |
| `categories.yaml`            | VW's format, plus `match_rule` (`exact` or `when_named`) for each category used for matching                                                                                                                                                                                        |
| `vehicles/<model>.yaml` (14) | What each model offers per year range, `status: drafted`, with numbered **NOTES** for review; `verified` entries for what Pax M. confirmed on 2026-12-22 (7 entries in 6 files); and in `ev9.yaml` one `accessory_readings` entry (a Kia addition, below)                   |
| `pipeline.yaml`              | Year window `current_year - 1` (2025 today) for both datasets (001-D1)                                                                                                                                                                                                                  |

**How it was built:** the option sets come from the 374 catalogue lines (2025+). Each model and year was then checked against public Kia Canada sources: press releases, auto123, guideautoweb, motorillustrated and others.

**How it was checked** (with VW's own loaders and parser, read only):

| Check                                                                             | Result                                                                                                                      |
| --------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Config loads and validates (no `CONFG_` errors)                                 | Pass                                                                                                                        |
| Catalogue lines parsed completely, no unknown word, no conflict                   | 374 of 374                                                                                                                  |
| Catalogue lines offered by their option set                                       | 374 of 374                                                                                                                  |
| Accessory model names resolved (`PE`, `Niro HEV`, …)                         | 22 of 22                                                                                                                    |
| Accessory trim texts parsed with no unknown word                                  | All                                                                                                                         |
| `verified` entries load and agree with the option sets (VW's `load_verified`) | 7 of 7                                                                                                                      |
| Accessory (model, year, trim) keys that find vehicles | 137 of 153. All 16 without a vehicle are explained by a `verified` entry (EV6 2026, Telluride 2026, five trims not offered in 2025) |

**Review status** (the details are in each file's NOTES; "Pax M." = confirmed by Pax M. on 2026-12-22):

| Model                                                                          | Item                                                               | Status                                                                                                                                                                                                                                                                                              |
| ------------------------------------------------------------------------------ | ------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Telluride                                                                      | No 2026; the accessory file lists 2026 (5 trims)                   | **Confirmed by Pax M.**: not available for 2026. `never_offered` 2026                                                                                                                                                                                                                       |
| EV6                                                                            | No 2026; the accessory file lists `EV6 PE` 2026 (6 trims)        | **Confirmed by Pax M.**: not available for 2026. `never_offered` 2026                                                                                                                                                                                                                       |
| Carnival HEV                                                                   | 2025 has no SX, but the accessory file lists it                    | **Confirmed by Pax M.**: not in the data, not offered. `never_offered` trim SX 2025                                                                                                                                                                                                         |
| EV9                                                                            | The accessory file's 2025 `GT`                                   | **Confirmed by Pax M.**: it is the Land w/GT-Line Pkg (e.g. `DOW6YBZ7ZBS0HH290`), not a GT trim. Recorded as an `accessory_readings` entry in `ev9.yaml`. All 57 parts listing `GT` for 2025 also list `Land AWD GT-Line Pack`, so no attachment changes; a false warning goes away |
| K4                                                                             | 2025 has no EX Premium (the accessory file lists `EX Prem`)      | **Confirmed by Pax M.**: not offered. `never_offered` trim EX Premium 2025                                                                                                                                                                                                                  |
| Sorento HEV / PHEV                                                             | 2025 has no LX (the accessory file lists it)                       | **Confirmed by Pax M.**: not offered. `never_offered` trim LX 2025 (both)                                                                                                                                                                                                                   |
| Sportage PHEV                                                                  | 2025 has no EX (the accessory file lists it)                       | **Confirmed by Pax M.**: not offered. `never_offered` trim EX 2025                                                                                                                                                                                                                          |
| Sorento (gas)                                                                  | Catalogue has 2025 only; US sources show 2026 and 2027 gas models  | **Confirmed by Pax M.**: a catalogue gap, to raise with Kia (section 9)                                                                                                                                                                                                                       |
| Soul                                                                           | Catalogue has 2025 only                                            | **Pax M.**: the Soul was offered until 2025                                                                                                                                                                                                                                                   |
| Niro                                                                           | Catalogue has 2025–2026                                           | **Pax M.**: 2027 left open (it may still come); no `never_offered` entry                                                                                                                                                                                                                    |
| EV4 | `GTL Premium FWD` (2026, 26 records) | **Decided by Pax M. 2026-12-23:** it is the catalogue's `GT-Line Limited FWD`. Standardized during accessory cleaning by an `accessory_readings` entry in `ev4.yaml` (model + trim text + year), not by a general keyword |
| EV4                                                                            | `GTL FWD` → GT-Line                                             | Matches the general reading and the catalogue                                                                                                                                                                                                                                                       |
| K4 Hatchback                                                                   | `GTL` → GT-Line Turbo, `GTL Limited` → GT-Line Turbo Limited | **Confirmed by Pax M.** with the 2026 K4 Hatchback vehicle list: LX, EX, EX+, EX Premium, GT-Line Turbo, GT-Line Turbo Limited (FWD; both GT-Line trims also with Red Interior). Its 8 codes are the catalogue's 8 model numbers. There is no plain GT-Line                                   |
| Seltos                                                                         | `SX Turbo` → SX                                                 | **Confirmed by Pax M.** The SX is not a turbo trim; turbo is kept only where a description or name states it, never inferred (not from the engine code either)                                                                                                                                |
| Carnival HEV 2027 LX, EV5 2027 GT, EV9 2027 6P/7P packages, Niro EV 2026 Wind+ | In the catalogue, not confirmed by a public source                 | Please check                                                                                                                                                                                                                                                                                        |

**Kia addition, `accessory_readings`** (in a vehicle file): standardizes an accessory trim name during accessory cleaning, for that model, the exact trim text (case ignored) and, optionally, the listed years. The replacement is then parsed with `keywords.yaml` as usual. It exists because a keyword alias applies to a whole model, while these fixes are specific to a model, trim and/or year (EV9 `GT` is the GT-Line package in 2025 but the GT trim from 2026; EV4 `GTL Premium FWD` is GT-Line Limited). Two entries today: EV9 2025 `GT` and EV4 2026 `GTL Premium FWD`. VW's loader ignores the key; the Kia build reads and validates it: model and years declared in the option sets, `read_as` parses with no unknown word, `reason`, `verified_by`, `verified_on` given.

## 5. Pipeline 2: accessories, step by step

The accessory pipeline runs in **two stages** (001-D3b). Stage 1 loads and cleans the records and writes them to a file. Stage 2 transforms them, and reads only that file, so it can be rerun later without reading the Excel file again.

**Stage 1: load and clean.** One row per record, on the **whole file**. Nothing is filtered by year and nothing is set aside for missing hours, because older records are the sources for the labour backfill.

| #  | Step          | What it does                                                                                                                                                   | Rules            | Expected *(prototype)*                        |
| -- | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- | ----------------------------------------------- |
| 1  | config        | Loads and validates config; a broken setting stops the run                                                                                                     | G-03             | —                                              |
| 2  | ingest        | Reads sheet `Accy List`, every column as text, with the Excel row number. The 8 ignored columns aren't read. Checks column completeness                      | R-01, R-15       | 2,462 records                                   |
| 3  | staging       | Renames and types the columns. Text stays as it came                                                                                                           | G-06, R-14       | —                                              |
| 4  | correct       | Applies `config/corrections.yaml`: confirmed fixes of known source errors, and exclusions (R-22). Each entry is targeted, guarded by the value it expects, counted, and logged | R-22, R-09 | 1 value corrected (C-001, `DOH14AP100` French 6P → 7P); 5 placeholder `TBD` records excluded (X-001) |
| 5  | dedupe        | Removes exact copies, ignoring case. Tags records that differ only in description                                                                              | R-11             | 0 removed, 1 pair tagged                        |
| 6  | fix_years     | Swaps reversed years and logs it; isolates invalid years                                                                                                       | R-06             | 1 swapped (row 368)                             |
| 7  | tag_window    | Marks the records whose range reaches 2025+. **Only these raise flags** in the later steps; the others are kept as possible labour sources, and a record that fails a check is simply not a source (counted in the log) | — | 1,628 in the window |
| 8  | tbd           | Quarantines records whose comment says TBD (`ETA TBD`, …) and reports them as data warnings. Placeholder part numbers are already excluded in step 4 | R-09 | Part number `TBD`, `tbd` → excluded by X-001, counted, not a warning; comment `ETA TBD` → quarantined, warning, not exported |
| 9  | resolve_names | Accessory model → catalogue model and submodel, through the aliases. An unknown name is never guessed                                                         | R-07, R-16       | 22 of 22 names in the window. 5 older names aren't in the config (`Forte`, `Forte 5 PE`, `K5`, `Rio/Rio5`, `Stinger`: 223 records before 2025): no flag, not sources. `Rio/Rio5` means both models (Rio and Rio5): split it when older years are built (rules R-27) |
| 10 | quality       | Part number format, number ranges, MSRP above cost; a record with no French description is set aside                                                         | R-01, R-03, R-05, G-05 | 0 issues; 1 without French description |
| 11 | trims         | Applies the vehicle files' `accessory_readings`; removes repeated trims and reports the record as a warning (R-10, changed 2026-12-29); reads each trim text into standard values (trim, package, drivetrain …), one trim per cell with `+` part of the name (R-25); isolates records with no trim | R-08, R-10, R-16, R-25 | 4 with no trim (in the window, after TBD); 2 records with a repeated trim (rows 872, 949) |

Stage 1 writes `db/clean/accessory_records_<run_id>.csv`: every record, its standard trims, its window tag and its status (continues, quarantined, set aside, outside the window).

**Stage 2: transform.** It reads only the stage 1 file.

| #  | Step          | What it does                                                                                                                                                   | Rules            | Expected *(prototype)*                        |
| -- | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- | ----------------------------------------------- |
| 12 | expand_trims  | One row per record and standard trim, for the whole clean file                                                                                                 | R-11             | 6,447 trim rows from 1,617 records in the window |
| 13 | fill          | Labour backfill on rows: same part, vehicle, standard trim and MSRP (section 5, *Labour hours backfill*)                                                     | R-02, R-03       | 3 rows filled, 0 conflicts                      |
| 14 | year_window   | Keeps the rows of records that reach 2025+, clipped to the window. Not earlier: the backfill's sources are often older records (R-23)                       | R-23            | 6,447 rows                                      |
| 15 | set_aside     | Rows still without hours are set aside (R-04). Each record gets a status: complete, partial or set aside                                                    | R-04, G-05       | 881 rows: 210 records whole, 1 partial          |
| 16 | expand_years  | One row per year, then repeats are removed again. Then checks that each fitment (part, vehicle, year, standard trim) comes from one record, in layers (R-24); 0 today after X-001 | R-11, R-24       | about 8,900 rows                                |
| 17 | lookup        | Resolves each unique (model, submodel, year, trim) key **once** (section 6)                                                                                    | R-07, R-16, R-17 | 137 of 153 keys                                 |
| 18 | build_dict    | Attaches every model number in the key's set to its parts                                                                                                      | —               | about 15,600 rows                               |
| 19 | coverage      | The other direction: vehicles with no parts (information only)                                                                                                 | R-21             | 111 vehicles                                    |
| 20 | verify        | Verified facts turn explained flags into info; writes the review files                                                                                         | —               | —                                              |
| 21 | export        | One sheet per accessory model name; part numbers as Excel text; VW's 9 columns plus `DescriptionFR`, `CommentsFR`                                           | G-01             | 22 sheets                                       |

This follows the order in KIA_DATA_RULES.md section 11, with two changes. The year window only tags records in stage 1 and filters in stage 2, after the fill. Labour is filled and set aside on trim rows.

### Corrections layer (step 4, R-22)

Known source errors that a person has confirmed are fixed by configuration, in `config/corrections.yaml`, not in code. A dispatcher reads the entries and calls one small function per action:

```
apply_corrections(records, entries, ctx)
  for each entry, in file order:
    selected = select(records, entry.where)                 # e.g. part_number = DOH14AP100
    selected = selected that pass entry.when                # guard: description_en contains "(7P)"
    target   = selected whose entry.column still holds entry.find   # "(6P)" still there
    if count(target) differs from entry.expect -> flag (NO_MATCH warning / TOO_BROAD issue), change nothing
    else ACTIONS[entry.action](records, target, entry)      # replace_text | set_value | exclude
         log each change: id, source row, column, old -> new, reason, verified_by
```

**Why it sits right after staging, before the duplicate check.**
- *Column names:* it uses the pipeline's names, so a renamed Excel header doesn't break an entry.
- *Originals:* staging has already saved the original values, so a correction never loses one.
- *Duplicates:* a correction can make two records identical. Coming first, the duplicate check then removes the copy without a special case. If `DOH14AP100`'s English were also aligned (`COMPLETE ASSY-CARPET MATS (7P)` vs `CARPET MATS (7P)`), rows 2147 and 2150 would become one record. (That is what the hand edit of the April file did, outside the corrections layer: R-22-Q2.)
- *TBD placeholders:* an exclusion here keeps them out of every check that keys on the part number. Three different `TBD` parts would otherwise be treated as copies of one part, flagged as the same part on the same vehicle, and could give each other labour hours.
- *Later checks:* the quality checks, the year checks and the labour backfill all see corrected values.
- *Reporting:* the correction log keeps the original error, so it still reaches the report sent to Kia.

**What it is not:**
- *Generic rules* stay in their steps: the year swap (R-06) and repeated trims (R-10) apply to any record that matches a pattern.
- *Vehicle-file trim readings* (`accessory_readings`) stay with the vehicle: they map a model's trim names, while a correction fixes one confirmed error in one record.

**Kept honest over time:** every entry states the value it expects and how many records it changes. When Kia fixes the source, the entry stops matching and raises `ACCESS_CORR_NO_MATCH`, so it can be removed. A selector that suddenly matches more records changes nothing and raises `ACCESS_CORR_TOO_BROAD`.

**Open (R-22-Q1):** `DOF14AC200RBQ` (Excel row 2148) is the mirror case: English 6P, French 7P. The French descriptions of rows 2147 and 2148 look swapped. C-002 is drafted, commented out, until confirmed.

**Every record and every row is accounted for.** Rows: trim rows in the window = exported or unmatched + set aside + copies. Records: read = complete + partial + set aside + quarantined + excluded + outside the window + copies. A test checks both.

### Worked example

```
source (made up)  ABC123 | Sportage PE | 2026–2026 | trims: EX, X-Line, X-Line | 0.5 h
trims             X-Line listed twice -> EX, X-Line (logged: duplicate_trim_removed)
resolve_names     Sportage PE -> Sportage (alias)
expand            (2026, EX), (2026, X-Line)
lookup            kia|sportage|(base)|2026|ex      -> Sportage EX AWD: 2 model numbers
                  kia|sportage|(base)|2026|x-line  -> Sportage X-LINE AWD: 3 model numbers
export            5 rows on sheet "Sportage PE"
```

`Sportage EX Premium` and `X-LINE Limited` aren't matched: they are different trims, and the record doesn't list them.

### Labour hours backfill (001-D3, approved; runs on trim rows, 001-D3b)

A record without labour hours is not exported (R-04). Before it's set aside, step 13 tries to fill it from another record of **the same part on the same vehicle**. "Same vehicle" is worked out from the config, not from the raw model text, so `EV6 PE` and `EV6` are the same vehicle.

```
for each record with blank labour hours (in the window):
  1. vehicle   = model + submodel of its model name, read with models.yaml / keywords.yaml
                 ("Sportage PE" -> Sportage | -, "Sorento HEV PE" -> Sorento | HEV, "Niro HEV" -> Niro | -)
     its trims = its Trim 1-8 values, read with keywords.yaml (standard trims, e.g. "EX Prem" -> EX Premium)
  2. candidates = records in the WHOLE file (any model year) with labour hours that have
                  - the same part number (exact)
                  - the same vehicle (model + submodel)
                  - the same MSRP, and the same dealer cost when both have one
                  - at least one standard trim in common
  3. one labour value among the candidates  -> fill it; tag filled_from_matching_record; log source rows (G-02, G-06)
     several different values               -> don't fill; DQ issue fill_conflict
     no candidate                           -> don't fill; incomplete: DQ issue missing_labour_hours, set aside (R-04)
```

The whole file is searched, not only the window. Older records of the same vehicle are often the only ones with hours.

| Measured on the April 2026 file (211 records without labour hours, 18 parts)    | Records       |
| ------------------------------------------------------------------------------- | ------------- |
| Fillable under today's R-02 (same model **text**)                         | 0             |
| Same part on any vehicle has hours (not allowed: labour differs by vehicle, A2) | 21            |
| Same part + same vehicle                                                        | 1             |
| + same MSRP and a shared trim (the plan)                                        | **1**   |
| Set aside after backfill                                                        | **210** |

The one fill is `CVF40AK020` (alloy wheel 19"), `EV6 PE` 2025–2026, row 2140. It takes 0.3 h from row 2087, `EV6` 2024 (shared trims Wind RWD and Land AWD, same price and cost). The other 17 parts have no hours on any record for their vehicle. 16 of them are wheels and wheel accessories (`000AK…`, `AMH40…`, `BEH40AKA00`) and 2 are comfort items (`000AM472007`, `000AM472010`). Those hours must come from Kia.

Tests (on trim rows since 001-D3b): a fill on the same part + vehicle + MSRP + trim; no fill across vehicles (`Sportage` hours never reach `Sportage HEV`); no fill when MSRP differs; a conflict when two candidates disagree; a source outside the window is used; the original blank is kept beside the filled value.

#### 001-D3b: backfill on records, or after the trims are exploded? (decided 2026-12-23: after, B)

**Decided by Pax M. 2026-12-23: B, on the exploded trim rows, in a separate transform stage.** The record-level pseudo-code above becomes: for each trim row without hours, the candidates are trim rows with hours that have the same part number, vehicle (model + submodel), standard trim (trim + package + drivetrain) and MSRP (and dealer cost when both have one). Year is ignored. The two-stage layout above deals with the cons: the window is applied after the fill (no second pool), and the set-aside comes after it (step 15). The DQ report shows each record as complete, partial or set aside. The comparison that led to the decision:

The plan above is approved. The open question is where it runs.

- **A. On records (step 10, as planned).** A record is filled if a donor record shares at least one trim.
- **B. On exploded rows (after step 12).** Each (part, vehicle, standard trim) row is filled only from a donor row with the same part, vehicle (model + submodel), standard trim (trim + package + drivetrain) and MSRP. Year is still not part of the key, because the donors are older years.

Measured on the April 2026 file (whole file exploded: 2,462 records → 9,465 trim rows; 211 records without hours → 884 trim rows in the window):

| | A. Records | B. Exploded rows |
|---|---|---|
| Filled | 1 record = all 6 of its trims (`CVF40AK020`, EV6 PE) | 3 trim rows of that record: Land AWD, Land AWD GT-Line Pkg, Wind RWD (the trims the 2024 donor lists) |
| Set aside | 210 records | 881 trim rows (210 records whole, plus 3 rows of `CVF40AK020`: Light RWD, the Premium and GT-Line Limited packages) |
| Conflicts | 0 | 0 |

**Pros of B**
- The rule is an exact key match (same part, vehicle, trim, price), with no "at least one trim in common". Each filled row names its donor row and trim, so it's clear exactly what was done.
- No over-reach. Under A, `CVF40AK020` gets 0.3 h on Light RWD and two packages that no record gives hours for. Under B, only the trims the donor actually covers are filled.
- Labour can differ by trim (wheel size, package content), so a trim-level fill is the safer reading.
- It fits a row-level design where one row is one part on one vehicle trim and year, and every row carries its own lineage.

**Cons of B**
- A record can be split, with some trim rows exported and others set aside. Counts and reconciliation (G-01, "records add up") must work in rows, not records. The DQ report must show partial records clearly.
- Donor rows come from the whole file, which step 6 has already cut to the window. B needs a second exploded pool for the history (9,465 rows today), or the window must be applied after the fill.
- Step order changes: the R-04 set-aside moves from step 10 to after step 12, so the record-level checks (steps 9–11) see records still missing hours.
- Trim names change between generations (EV6 2024 vs EV6 PE trims), so B finds fewer donors.
- Time cost is small: about 10,000 rows, seconds at most.

**Effect today** is one record either way: 6 rows filled (A) or 3 (B). The choice matters for traceability, and for future files where a donor covers only some trims.

## 6. The trim lookup (the main new logic)

Both sides are read with **the same vocabulary** (`keywords.yaml`), so `EX Prem`, `EX Premium` and `EX PREMIUM` become one value. The lookup then compares standard values, not text.

```
fits(part, vehicle)  =  same model, submodel and year
                        and same trim + package           (exact: "EX" is not "EX Premium")
                        and same drivetrain, seating, transmission, body style
                                                          (only when BOTH name one: "LX FWD" fits only the FWD LX;
                                                           "Land AWD" fits "Land w/ GT-Line Package", which names none)
```

The rule for each category is `match_rule` in `config/categories.yaml`: `exact` for trim, package and appearance; `when_named` for the rest. Interior, exterior colour, battery range and `PE` are never compared.

- Interior colour never narrows a match: `SX` fits both `SX (Black Int.)` and `SX (Red Int.)`.
- As for VW, a part gets **every** model number in its set. There is no scoring and no best match.
- This replaces the notebook's partial text search, which closes finding F4: `Sorento` can no longer match `Sorento Hybrid`.

| Miss                                   | Flag                                                               | Today                                           |
| -------------------------------------- | ------------------------------------------------------------------ | ----------------------------------------------- |
| Model not known                        | `ACCESS_LOOKUP_UNKNOWN_MODEL_NAME` (critical, R-07)              | none                                            |
| Model known, year not in the catalogue | `ACCESS_LOOKUP_YEAR_*` (as VW)                                   | EV6 PE 2026 (6 trims), Telluride 2026 (5 trims) |
| Model and year known, trim not offered | `ACCESS_LOOKUP_TRIM_NOT_OFFERED` (new; lists the trims that are) | 5 trims, below                                  |
| Trim text has an unknown word          | `ACCESS_LOOKUP_TRIM_UNKNOWN` (new)                               | none after the aliases in D6                    |

Trims the accessory file lists but the catalogue doesn't offer that year:

| Accessory model, year | Trim            | Catalogue has                                                                |
| --------------------- | --------------- | ---------------------------------------------------------------------------- |
| Carnival HEV 2025     | SX              | EX, LX+, SX+                                                                 |
| K4 2025               | EX Prem         | LX, EX, EX+, GT-Line Turbo, GT-Line Turbo Limited                            |
| Sorento HEV PE 2025   | LX              | EX, SX                                                                       |
| Sorento PHEV PE 2025  | LX              | EX, SX                                                                       |
| Sportage PHEV 2025    | EX              | EX Premium, SX                                                               |

Most look like a year range that covers a trim introduced a year later. They're flagged once per key. Pax M. confirmed all five on 2026-12-22; they are `never_offered` facts, so their flags drop to info.

## 7. Tests

Same structure as VW (`pytest`, small unit tests per module, end-to-end runs on the real files). Tests that carry over with their module are copied and given Kia values.

| Test file                                                                                  | Origin        | Cases                                                                                                                                                                                                                                                                |
| ------------------------------------------------------------------------------------------ | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `test_config_helpers`, `test_messages`, `test_logging_helpers`, `test_new_vehicle` | VW            | Real config is valid; every broken setting gives its message; overlapping years rejected; unknown column rejected                                                                                                                                                    |
| `test_parse_helpers`                                                                     | VW + Kia      | `K4 (HB)` → Hatchback; `Sorento Plug-in Hybrid EX PHEV AWD` → PHEV, EX; `Sortento` → Sorento; `GT-Line Turbo Limited` not read as `GT-Line`; `EX+` ≠ `EX`; `Wind +` = `Wind+`; every interior spelling; `w/Prem Pkg` = `w/Premium Package` |
| `test_ingest_helpers`                                                                    | VW + Kia      | Full-file copy removed; lines with the same description + model number (any case) reduced to one, whatever their `Style_ID` or `Package`; a model number with two descriptions or two years flagged                                                              |
| `test_validate_helpers`, `test_verify_helpers`                                         | VW            | Option not offered; contradicted fact; covered flag drops to info                                                                                                                                                                                                    |
| `test_record_helpers`                                                                    | **New** | See the rule table below                                                                                                                                                                                                                                             |
| `test_trim_helpers`                                                                      | **New** | See the rule table below                                                                                                                                                                                                                                             |
| `test_lookup_helpers`                                                                    | VW + Kia      | `EX` doesn't match `EX Premium`; `LX FWD` matches FWD only; `EX` matches AWD and FWD (Seltos); colour ignored; `Sorento` never matches HEV or PHEV; each miss gets its own flag; one lookup per key                                                        |
| `test_accessory_helpers`                                                                 | VW + Kia      | Missing sheet or column stops the run; ignored columns not read; French text intact; part numbers exported as text                                                                                                                                                   |
| `test_end_to_end`, `test_accessories_end_to_end`                                       | VW + Kia      | Section 1 counts; records add up; every exported model number traces to a lookup line; a rerun gives the same files; locked or missing file stops the run                                                                                                            |

**Every confirmed rule has at least one test:**

| Rule             | Test case                                                                                                                                                                                                                                                                |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| R-01             | `9999711002` stays text; `AB 12` and `AB/12` flagged; a rule with `enforce: false` raises nothing; the value is never changed                                                                                                                                    |
| R-02 | Same part, vehicle, standard trim and MSRP → row filled and logged with its source row; a trim the source doesn't list → not filled (record partial); different vehicle, MSRP or dealer cost → not filled; dealer cost blank on one side → filled; two different values → `fill_conflict`; a source outside the window is used |
| R-03, R-12       | A filled description is never changed; a blank one is filled                                                                                                                                                                                                             |
| R-04, G-05 | All rows blank → record set aside whole; some rows filled → record partial, filled rows exported; two blanks → reported under the more important column |
| R-05             | 4.0 h passes; outside a set range → flagged; an empty limit → no check                                                                                                                                                                                                 |
| R-06             | 2025–2023 → 2023–2025 and logged; blank, text or `2025.5` → isolated                                                                                                                                                                                               |
| R-07             | Unknown model → critical; year not offered → flagged for that year only                                                                                                                                                                                                |
| R-08             | No trims → isolated with `data_issue`; expanded to all trims with `all_trims_of_model`                                                                                                                                                                              |
| R-09 | Part number `TBD`, `tbd` → excluded by X-001, counted, not a warning; comment `ETA TBD` → quarantined, warning, not exported |
| R-10, G-07       | `LX`, `lx`, `LX` → one trim, first spelling and column kept; the kept row tagged `duplicate_trim_removed` / `duplicate_trim_in_row`, the copy logged with its column, the record reported as a warning; a trim in two different records is not touched by R-10 |
| R-23 | Window 2025+: `2023–2025` kept, `2020–2022` removed, `2026–2024` (backwards) kept, a blank year kept and counted; expanded years trimmed to 2025+; a `max_year` before `min_year` → error; the backfill still finds sources outside the window |
| R-24 | Two records with the same part, vehicle, year and trim: identical → one removed as a copy; description only → both kept, `description_variation`; different MSRP → both kept and reported; `TBD` part numbers never reach the check |
| R-25 | `LX+`, `Premium +`, `LX+ IVT` → one trim each, no flag; `LX, EX` or `LX / EX` → flagged for review, not split |
| G-08 | After filtering, removing copies and exclusions, each row's source row still points to its Excel row; every expanded row carries its record's source row |
| R-11             | Copies removed after each of the three steps; the `DOH14AP100` pair is kept and tagged                                                                                                                                                                                 |
| R-13, R-14       | Different French for the same English → no flag; double spaces and dashes unchanged                                                                                                                                                                                     |
| R-15 | Blank comment → no flag; column 20% filled or more → nothing; below 20% → warning; completely empty → DQ issue |
| R-16, R-17 | EV4 `GTL` → `GT-Line`; K4 `GTL` → `GT-Line Turbo`; `accessory_readings`: EV4 2026 `GTL Premium FWD` → GT-Line Limited FWD, EV9 2025 `GT` → Land w/GT-Line Pkg, EV9 2026 `GT` stays the GT trim, a reading for another year or model does nothing; `Land AWD GT-Line Pkg` matches the GT-Line package only |
| R-18 – R-20     | Covered by the ingest and parse tests                                                                                                                                                                                                                                    |
| R-22 | C-001 changes only `DOH14AP100`'s French and only while it says `(6P)` and the English says `(7P)`; a second run with the value already fixed → `ACCESS_CORR_NO_MATCH`, nothing changed; a `where` that matches 2 records when 1 is expected → `ACCESS_CORR_TOO_BROAD`, nothing changed; the original value kept; an excluded record counted in the reconciliation; two records made identical by a correction are removed as copies |
| R-21             | Both directions reported; counts match the review file                                                                                                                                                                                                                   |
| G-01, G-02, G-06 | Rows and records add up (section 5); each change has source row, old value, new value and rule; originals kept |

**Acceptance before sign-off:** all tests pass, the real run matches the section 1 baseline (or each difference is explained), and a person checks a sample of 20 exported rows against the Kia file. The VW test suite must still pass unchanged (304 today).

## 8. Decisions

| ID      | Question                                                                     | Recommendation                                                                                                                                                                                                                                                                                                                                                                                  | Why                                                                                                                                                    |
| ------- | ---------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 001-D1  | Year window                                                                  | **Decided 2026-12-22: `current_year - 1`, in `config/pipeline.yaml`**, for both datasets (2025 today)                                                                                                                                                                                                                                                                                 | Moves on by itself: on 2027-01-01 the window starts at 2026 and 2025 drops out                                                                         |
| 001-D2  | 108 descriptions have two or three model numbers (e.g. 14 and 17 characters) | **Decided 2026-12-22: attach all.** Each catalogue line is its own vehicle SKU                                                                                                                                                                                                                                                                                                            | The user confirmed that a model number points to one unique vehicle; description + model number identify it, `Style_ID` and `Package` are not used. **2026-12-29:** at most 2 numbers per line (Kia may keep the old number next to the new); more than 2 → DQ error, still attached (rules R-18, R-26) |
| 001-D3  | 211 records (18 parts) have no labour hours | **Decided 2026-12-23: backfill from the same part on the same vehicle, then set aside (section 5).** | Measured: 3 trim rows filled; 210 records set aside whole, 1 partly |
| 001-D3b | Backfill on records or on exploded trim rows? | **Decided 2026-12-23: on trim rows, in a separate transform stage (stage 2).** Stage 1 cleans the whole file; stage 2 explodes, fills, applies the window, sets aside | Exact, traceable fills; no hours copied to trims no record covers |
| 001-D4  | `TBD` records | **Decided 2026-12-22, changed 2026-12-24:** placeholder part numbers are not legitimate data and are **excluded** by the corrections layer (X-001); records with TBD wording in a comment (`R0F17AP110`, `ETA TBD`) are **quarantined** and reported as data warnings (R-09) | A placeholder is not a part; a comment TBD is a real part that isn't ready |
| 001-D5  | How exact is the trim match? | **Decided 2026-12-23: exact trim + package**; drivetrain only when named; colour ignored | Keeps `EX` parts off `EX Premium` |
| 001-D6  | Trim aliases and vehicle availability | **Decided 2026-12-22: attachment and identification come from the config.** Reviewed 2026-12-22/23 (Pax M.): 7 `verified` entries, 2 `accessory_readings` (EV9 2025 `GT`, EV4 2026 `GTL Premium FWD`), K4 `GTL` and Seltos `SX Turbo` confirmed. Open: four unconfirmed catalogue items (section 4) | The user validates and approves the YAML setup |
| 001-D7  | Export columns                                                               | **Decided 2026-12-22: VW's 9 columns (`Part, ModelName, Description, Price, Hours, Comments, Variant, Year, Model`) plus the French columns `DescriptionFR` and `CommentsFR`**                                                                                                                                                                                                      | The French description is essential, so it reaches the output                                                                                          |
| 001-D8  | Minimum fill for the comment columns (R-15) | **Decided 2026-12-23: 20%.** Below 20% filled → warning; a completely empty comment column → DQ issue | Comments are 32% filled today, so no warning now |
| 001-D9  | Share code with VW, or copy it?                                              | **Decided 2026-12-22: copy** the modules into KIA, kept separate from VW                                                                                                                                                                                                                                                                                                                  | VW is in user testing and stays untouched                                                                                                              |
| 001-D10 | Number limits (R-05) | **Decided 2026-12-23:** VW's checks (MSRP above cost, prices not 0, labour not negative); upper limits left empty | All 1,628 records pass today, and limits can be added in the config |

## 9. Questions for Kia or the data source

| Topic                         | Detail                                                                                                                                           |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| Accessories without a vehicle | Telluride 2026 and EV6 2026 parts are listed, but neither vehicle is sold in Canada for 2026 (section 4). Ask Kia to drop or relabel them        |
| Catalogue gap                 | No gas Sorento for 2026–2027 in the catalogue (confirmed by Pax M. 2026-12-22)                                                                  |
| Labour hours                  | 17 parts (210 records) have no hours on any record for their vehicle (section 5)                                                                 |
| Trim / year pairs             | Section 6: five confirmed not offered; ask Kia to correct the year ranges                                                                        |
| Repeated trims                | Rows 872 and 949 (`DWF21ACA00CA` cross bars, Sportage PE 2026 and Sportage 2023–2025) list `X-Line Limited` twice. Is another trim missing? (R-10) |
| Records with no trims         | `DWH46AP000` mud flaps ×4 (Sportage HEV / PHEV, with and without PE): which trims do they fit? (R-08, validated 2026-12-29) |
| `SP751V` – `SP756V`      | Six 2027 Sportage rows with a 6-character code that doesn't look like a model number. No effect today: no accessories for 2027                   |
| Vehicles with no parts | Reported for information only (R-21), not as issues (Pax M. 2026-12-23). Expected today: no 2027 accessories exist yet, and Sportage HEV 2026 / PHEV 2025–2026 `EX Premium` get no parts |

## 10. Known limits

- The file names only `Sportage` for `Sportage PE`. `PE` (facelift) isn't in the catalogue, so it's handled as an alias. Row 183 (`Sorento PE` 2021–2025, finding A9) isn't flagged, because its wrong years fall outside the window.
- `DOH14AP100` (EV9) appears twice per vehicle in the export, once per description, because R-11 keeps both records. *(With the hand-edited April file, R-22-Q2, the two records are identical and only one is kept.)*
- Comments such as `NOT COMPATIBLE WITH GT 2.5T` are exported as text and don't affect matching (R-15).

## 11. Build order

The phases, tasks and tests are in the plan: [001_kia_pipeline.md](../plans/001_kia_pipeline.md).
