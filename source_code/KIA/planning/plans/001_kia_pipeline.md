# 001 — Kia Accessory Pipeline: Plan

**Status:** Plan — waiting for approval
**Updated:** 2026-12-24
**Next:** user approves this plan, including the plan decisions P1–P5; then Phase 0 starts
**Links:** idea [001_kia_pipeline_design.md](../ideas/001_kia_pipeline_design.md) (approved, 001-D1 – 001-D10) · rules [KIA_DATA_RULES.md](../../KIA_DATA_RULES.md) · reference system [VW ARCHITECTURE.md](../../../VW/ARCHITECTURE.md)
**Summary:** Build Kia's two pipelines (vehicles, then accessories in two stages) in `source_code/KIA` by copying and adapting VW's modules, with trim-level matching driven by the config.

## Outcome

1. **`python run_ingest.py`** reads `datasets/kia_models_catalogue.csv` and writes `db/final/vehicles_<run_id>.csv`: one row per vehicle SKU (description + model number), model years 2025+, every description fully parsed and checked against `config/vehicles/*.yaml`.
2. **`python run_accessories.py`** reads `KIA <yyyymm> Accessories Application Chart.xlsx` and runs two stages (001-D3b):
   - **Stage 1, load and clean:** one row per record, whole file. Writes `db/clean/accessory_records_<run_id>.csv`.
   - **Stage 2, transform:** reads only the stage 1 file. Explodes trims, backfills labour, applies the year window, sets aside, explodes years, looks up model numbers, exports.
   - `--stage transform` reruns stage 2 from the latest clean file, without reading the Excel file (P1).
3. **The export** `output/kia_accessories_<run_id>.xlsx`: one sheet per accessory model name (22 today). Each row is one part on one vehicle in one year, with its Kia model number. Columns: VW's 9 (`Part, ModelName, Description, Price, Hours, Comments, Variant, Year, Model`) plus `DescriptionFR` and `CommentsFR` (001-D7).
4. **Every gap is logged with a code and listed for review:**
   - records corrected or excluded by `config/corrections.yaml` (R-22), quarantined (TBD comment), set aside (no trim, no French description, no hours) or partial;
   - parts with no vehicle (`ACCESS_LOOKUP_*`);
   - vehicles with no parts (information only, R-21).
5. **VW is not changed.** VW's modules are copied, not imported (001-D9). VW's test suite passes unchanged.

**Written to disk** (same layout as VW):

| File | Content |
|---|---|
| `db/final/vehicles_<run_id>.csv` | The vehicles, for the accessory lookup |
| `db/clean/accessory_records_<run_id>.csv` | **New.** Stage 1 output: every record, with its standard trims, window tag and status |
| `db/logs/…` | Run log, steps, changes, flags |
| `db/dq/accessory_lookup.csv`, `db/dq/accessory_runs.csv` | One row per lookup key; one summary row per run |
| `db/review/accessory_review.csv` | Every flagged record, row, key and vehicle, with the flag fields; records shown as complete, partial or set aside |
| `output/<run_id>.xlsx` | The export (git-ignored) |

**Success criteria (April 2026 accessory file, catalogue as of 2026-12-22)**

- [ ] Vehicles: 1,736 lines read; 752 in 2025+; 374 after removing repeats on description + model number; 374 of 374 parsed with no unknown word and offered by their option set; 0 model numbers with two descriptions or years.
- [ ] Stage 1: 2,462 records read; 0 exact copies, 1 pair tagged (`DOH14AP100`); 1 year range swapped (row 368); 1,628 records tagged in the window.
- [ ] Corrections: C-001 changes 1 value (`DOH14AP100` French 6P → 7P); X-001 excludes the 5 placeholder `TBD` records; every change logged with its original value.
- [ ] Stage 1, in the window: 1 quarantined (`R0F17AP110`, comment TBD), 4 set aside with no trim, 1 set aside with no French description; 22 of 22 model names resolved; 0 part number or number-check issues.
- [ ] Stage 1, outside the window: the 223 records with names not in the config (`Forte`, `Forte 5 PE`, `K5`, `Rio/Rio5`, `Stinger`) raise no flag and aren't labour sources; counted in the log.
- [ ] Stage 2: 6,447 trim rows in the window; 3 rows filled from `EV6` 2024 (row 2087), 0 conflicts; 881 rows set aside; records: 1,406 complete, 1 partial (`CVF40AK020`), 210 set aside whole.
- [ ] About 8,900 (part, trim, year) rows; 153 lookup keys, 137 found, 16 flagged and all 16 explained by a `verified` entry (their flags drop to info).
- [ ] About 15,600 export rows on 22 sheets, with the 11 columns in order; part numbers are Excel text.
- [ ] 111 vehicles with no parts, reported as information (108 of them model year 2027).
- [ ] Rows add up (trim rows in the window = exported or unmatched + set aside + copies) and records add up (read = complete + partial + set aside + quarantined + excluded + outside the window + copies).
- [ ] Every exported model number traces to one lookup line by its key; a rerun with no change gives identical files; `--stage transform` on the same clean file gives the same export.
- [ ] Comment columns 32% filled: no completeness warning.

---

## Plan decisions (to approve with the plan)

| ID | Question | Proposal |
|---|---|---|
| P1 | How are the two stages run? | One command runs both. `run_accessories.py --stage transform` reruns stage 2 alone from the latest `db/clean/` file. Stage 1 is rerun when the accessory file, the aliases, the keywords or the `accessory_readings` change |
| P2 | Which stage 1 records raise flags? | Only records whose years reach the window. Out-of-window records are kept as labour sources; if one fails a check, it is just not a source, and the count goes in the log |
| P3 | The labour source key | Same part number, vehicle (model + submodel), standard trim (trim + package + drivetrain values) and MSRP, plus dealer cost when both have one. Year is ignored. Quarantined or invalid records are never sources |
| P4 | Vehicle id prefix | `KIA-` (VW uses `VW-`) |
| P5 | Branch | Build on a new branch `feature/kia-pipeline`, from `feature/kia-data-analysis`; nothing goes to `dev` or `main` until you say so. Version scope: MINOR (new OEM) |

---

## Phase 0 — Project setup

- [ ] **Branch** (P5). The uncommitted planning and config files are committed first, on the Kia branch.
- [ ] **Folder** `source_code/KIA/` as in the design (section 3): `run_ingest.py`, `run_accessories.py`, `new_vehicle.py`, `pipeline/`, `tests/`, `db/` (with `README.md`), `output/`, `requirements.txt`, `.gitignore` entries for `db/` run files and `output/` as VW has them.
- [ ] **Copy VW's modules** into `KIA/pipeline/` (001-D9): `logging`, `storage`, `message`, `clean`, `parse`, `validate`, `verify`, `ingest`, `lookup`, `config`, `accessory` helpers. Not copied: `text_helpers`, `resolve_helpers` and the part-number proof. Every path and the `VW-` prefix point to KIA (P4). A header line in each copied file names its VW source and date.
- [ ] **Copy the matching tests** and set them to Kia values. The ones that test VW-only behaviour (part-number proof, units ÷ 100, comment HTML cleaning) are dropped, and the drop is noted in the decision log.
- [ ] **Planning files:** `planning/README.md` (index, lifecycle as VW's) and `planning/open_items.md` (the open items below). `CHANGELOG.md` for KIA.

**Done when:** the copied tests pass on the Kia config; `git diff` shows no change under `source_code/VW/` from this work; VW's own suite still passes.

## Phase 1 — Config

The vocabulary, models and 14 vehicle files already exist (drafted and reviewed 2026-12-22/23).

- [ ] **`categories.yaml` `match_rule`:** the config loader reads it and accepts only `exact` or `when_named` for categories with `use_for_matching: true`. The validate step skips categories with `use_for_matching: false` (interior, exterior colour, battery range, generation).
- [ ] **`accessory_readings`** (Kia addition): `config_helpers.load_accessory_readings()` reads them from the vehicle files and validates:
  - `trim`, `read_as`, `reason`, `verified_by` and `verified_on` are given;
  - the years, if listed, are declared in the file's option sets;
  - `read_as` parses with no unknown word;
  - no two entries share a model, trim text and year.
  Errors are `CONFG_VALUE_INVALID` / `CONFG_UNKNOWN_REFERENCE` / `CONFG_DUPLICATE_ENTRY`.
- [ ] **`config/accessories.yaml`:**
  - source sheet `Accy List`, header row 1, the 23 used columns and their renames; the 8 ignored columns are listed and not read;
  - number checks (001-D10): MSRP above cost, prices not 0, labour not negative, upper limits empty;
  - part number format rules with an `enforce` flag (R-01), values never changed;
  - `column_completeness` for comments EN / FR: `min_filled: 0.20`, below → warning, empty → issue (001-D8);
  - TBD condition for comments: `TBD` as a word in either comment (R-09, 001-D4); placeholder part numbers are an exclusion in `corrections.yaml`;
  - the `export:` block with the 11 columns and headers (001-D7).
- [ ] **New `config/corrections.yaml`** (R-22): `corrections:` C-001 and `exclusions:` X-001 as in KIA_DATA_RULES.md; C-002 drafted and commented out (R-22-Q1). `config_helpers.load_corrections()` validates each entry:
  - `id` unique; `action` known; `column` and every `where` / `when` column exist in the pipeline columns;
  - `replace_text` has `find` and `replace`; `set_value` has `value`;
  - `expect` is a whole number or `any`;
  - `reason`, `verified_by` and `verified_on` are given.
- [ ] **`pipeline.yaml`:** `sources.accessories`; both windows `current_year - 1` (001-D1, already there).
- [ ] **`messages.yaml`:** VW's entries that still apply, plus the new Kia codes. Working names, final in this phase:

  | Code | Severity | When |
  |---|---|---|
  | `VEH_DEDUPE_LINE_REPEATED` | info | A catalogue line repeats an earlier description + model number |
  | `VEH_DEDUPE_NUMBER_REUSED` | issue | After dedupe, a model number has two descriptions or two years |
  | `ACCESS_SRC_COLUMN_SPARSE` / `_COLUMN_EMPTY` | warning / issue | A comment column is below 20% / completely empty |
  | `ACCESS_RECORD_YEARS_SWAPPED` / `_YEARS_INVALID` | info / issue | R-06 |
  | `ACCESS_RECORD_TBD` | warning | R-09: comment TBD, quarantined |
  | `ACCESS_CORR_APPLIED` / `ACCESS_CORR_EXCLUDED` | info | R-22: a correction changed a value / an exclusion took a record out |
  | `ACCESS_CORR_NO_MATCH` / `ACCESS_CORR_TOO_BROAD` | warning / issue | R-22: matched nothing (source fixed?) / matched more than expected (nothing changed) |
  | `ACCESS_QUALITY_PASSENGER_MISMATCH` | issue | `6P` / `7P` differs between the English and French description; info once corrected |
  | `ACCESS_RECORD_DESCRIPTION_VARIANT` | info | R-11: copies that differ only in description, kept and tagged |
  | `ACCESS_QUALITY_PART_NUMBER_FORMAT`, `ACCESS_QUALITY_NO_FRENCH_DESCRIPTION` | issue | R-01, R-03 |
  | `ACCESS_TRIM_NONE` / `ACCESS_TRIM_REPEATED` / `ACCESS_TRIM_READING_APPLIED` | issue / **warning** / info | R-08, R-10 (repeat removed, record reported: may hide a missing trim; changed 2026-12-29), `accessory_readings` |
  | `ACCESS_TRIM_MULTIPLE_IN_CELL` | warning | R-25: a trim cell holds `,` `;` `/` or `and` (not `+`); reported, not split |
  | `CAT_MODEL_NUMBERS_OVER_LIMIT` | issue | R-18: a catalogue line (description + year) has more than 2 model numbers; all still attached |
  | `CAT_MODEL_NUMBER_LENGTH` | warning | R-26: a model number that isn't 14 or 17 characters (e.g. `TOW5ZHZBS0DD1MO`) |
  | `ACCESS_RECORD_SAME_FITMENT` | issue | R-24 layer 3: two records give the same part, vehicle, year and trim with a different price, cost or labour (handling open, R-24-Q1) |
  | `ACCESS_FILL_FILLED` / `_CONFLICT` / `_MISSING_LABOUR` / `ACCESS_RECORD_PARTIAL` | info / issue / issue / warning | R-02 – R-04, 001-D3b |
  | `ACCESS_LOOKUP_TRIM_NOT_OFFERED` / `_TRIM_UNKNOWN` | warning / issue | Section 6 of the design |

- [ ] **Config review gate:** you check the 14 vehicle files and set `status: reviewed` with `reviewed_by` / `reviewed_on`. Files still `drafted` are named in every run's flags, as VW does. The four unconfirmed catalogue items (Carnival HEV 2027 LX, EV5 2027 GT, EV9 2027 6P/7P packages, Niro EV 2026 Wind+) don't block the build: they're catalogue-only and no accessories list them.

**Done when:** the real config loads; each broken setting in a test gives its `CONFG_` code and names the setting; every code the code can raise is in `messages.yaml`, and every entry there is used (test).

## Phase 2 — Vehicle pipeline

- [ ] **`ingest_helpers.dedupe_vehicles()`** (R-18), before the key check:
  - removes exact copies, then keeps one line per description + model number, case ignored; the first line is kept and `Style_ID`, `Package` and the other columns aren't compared (`VEH_DEDUPE_LINE_REPEATED`, counted);
  - afterwards, a model number with more than one description or year is `VEH_DEDUPE_NUMBER_REUSED`.
- [ ] **Key check** changes from (model number, year) to (description, model number); all numbers of a description are kept (001-D2); more than 2 per line → `CAT_MODEL_NUMBERS_OVER_LIMIT`.
- [ ] **`standardize_names`** (R-28): `models.yaml` aliases applied to the catalogue `Description` (ingest) and to the accessory model and trim columns (stage 1, staging), keyword by keyword; originals in `standardized_from`, every change logged; the accessory duplicate check ignores `standardized_from`.
- [ ] **`run_ingest.py`** as VW's: config → ingest → staging → year_window → dedupe → clean → parse → validate → verify → write.
- [ ] **Tests:** `test_ingest_helpers` (the full-file copy, the two K4 HB 2026 lines that differ only in `Style_ID`, any-case repeats, a reused number flagged); `test_parse_helpers` with the Kia cases in design section 7; `test_end_to_end` with the counts above.

**Done when:** a real run gives 374 vehicles with 0 unknown words and 0 option-set problems, and a rerun reports 0 rows added, removed or changed.

## Phase 3 — Accessories, stage 1: load and clean

New `pipeline/record_helpers.py`; `accessory_helpers` adapted.

- [ ] **`read_accessories`** (adapted): sheet, header row 1, the 23 columns as text, the Excel row number; missing sheet or column stops the run. Column completeness (R-15, 001-D8).
- [ ] **`stage_accessories`** (adapted): renames, types, lineage (source row, original values). No status filter: Kia has none.
- [ ] **New `pipeline/correction_helpers.py`** (step 4, right after staging, R-22):
  - `select_records(df, where, when)`: equality, `contains` and `matches` (case ignored); returns the matching rows;
  - one function per action: `replace_text` (whole-word, only where the value still holds `find`), `set_value`, `exclude`. Each returns the changed frame and its change rows;
  - `apply_corrections(df, spec, ctx)`: the dispatcher. It checks each entry's count against `expect` before acting; a mismatch flags and changes nothing. It logs every change and keeps the original values.
- [ ] **`remove_duplicates`** (adapted): exact copies, ignoring case; the description-only pair is kept and tagged (R-11).
- [ ] **`record_helpers.fix_years`:** swaps reversed years and logs it; blank, text or `2025.5` → isolated (R-06).
- [ ] **`record_helpers.tag_window`:** `in_window` = the record's years reach 2025+. From here on, flags are raised only for `in_window` records (P2).
- [ ] **`record_helpers.find_tbd`:** quarantines comment-TBD records with `ACCESS_RECORD_TBD` (R-09).
- [ ] **`resolve_names`** (VW's): on each unique name; unknown in the window → `ACCESS_LOOKUP_UNKNOWN_MODEL_NAME` (critical); unknown outside → not a source, counted.
- [ ] **`check_quality`** (adapted): part number format (R-01), number checks (R-05), MSRP above cost; no French description → set aside (R-03); EN / FR passenger count mismatch → `ACCESS_QUALITY_PASSENGER_MISMATCH` (info when a correction covers it).
- [ ] **New `pipeline/trim_helpers.py`:**
  - `apply_readings`: the `accessory_readings` for the record's model, trim text and years, logged before → after;
  - `clean_trims`: Trim 1–8 → list; repeats removed, first spelling and column kept, the copy logged with its column, the record flagged `ACCESS_TRIM_REPEATED` (R-10); `+` is part of a name, a cell with `,` `;` `/` or `and` → `ACCESS_TRIM_MULTIPLE_IN_CELL` (R-25); none → set aside (R-08);
  - `read_trims`: each trim text, read with the shared vocabulary into standard values (trim, package, drivetrain, …); an unknown word → `ACCESS_LOOKUP_TRIM_UNKNOWN` (in the window only).
- [ ] **`write_clean`:** `db/clean/accessory_records_<run_id>.csv` with every record, its standard trims (as text), `in_window` and its stage 1 status.
- [ ] **Tests:** `test_correction_helpers` (the R-22 cases in design section 7), `test_record_helpers` and `test_trim_helpers`, covering the rules in design section 7 (R-01, R-03, R-05, R-06, R-08 – R-11, R-15, R-16, R-22, R-25, G-08).

**Done when:** a real stage 1 run gives the stage 1 counts in the success criteria, and every set-aside or quarantined record has a coded reason.

## Phase 4 — Accessories, stage 2: transform

- [ ] **`trim_helpers.expand_trims`:** one row per record and standard trim, for the whole clean file.
- [ ] **`record_helpers.fill_labour`** on trim rows (P3): one value → fill, tag `filled_from_matching_record`, log the source row (`ACCESS_FILL_FILLED`); different values → `ACCESS_FILL_CONFLICT`; none → stays blank. The original blank is kept beside the filled value.
- [ ] **`year_window`** (VW's `filter_by_year_window` on the tag): keeps rows of `in_window` records, years clipped.
- [ ] **`record_helpers.set_aside`:** rows without hours → `ACCESS_FILL_MISSING_LABOUR`; each record gets complete / partial / set aside; partial → `ACCESS_RECORD_PARTIAL`, naming the trims missing hours.
- [ ] **`expand_years`:** one row per year; repeats removed again (R-11); then the fitment check (R-24): part + vehicle + year + standard trim from more than one record → identical: copy removed; description only: `ACCESS_RECORD_DESCRIPTION_VARIANT`; price, cost or labour differ: `ACCESS_RECORD_SAME_FITMENT`.
- [ ] **`lookup_helpers`** (adapted):
  - the vehicle index groups by (model, submodel, year) and keeps each vehicle's standard values;
  - `fetch` resolves each unique (model, submodel, year, standard trim) key once, with `match_rule` per category (001-D5: trim and package exact; drivetrain, seating, transmission, body style only when both name one; interior, colour, battery range, `PE` never);
  - misses: `ACCESS_LOOKUP_YEAR_*` (as VW), `ACCESS_LOOKUP_TRIM_NOT_OFFERED` (lists the trims that are offered).
- [ ] **`build_dict`:** every model number in the key's set attached to its rows (001-D2).
- [ ] **`coverage`:** vehicles with no parts, information only (R-21).
- [ ] **`verify`** (VW's): `never_offered` facts turn the 16 explained flags into info.
- [ ] **`export_accessories`** (adapted): 22 sheets, the 11 columns, part numbers as text.
- [ ] **`run_accessories.py`** with `--stage transform` (P1), `--source`, `--no-export`, as VW's.
- [ ] **Tests:** `test_record_helpers` (fill on rows: the R-02 and R-04 cases in design section 7, including a partial record and a source outside the window); `test_lookup_helpers` (`EX` ≠ `EX Premium`, `LX FWD` fits only FWD, Seltos `EX` fits AWD and FWD, colour ignored, `Sorento` never matches HEV or PHEV, EV9 2025 `GT` → Land w/GT-Line Pkg, EV9 2026 `GT` → GT, one lookup per key); `test_accessory_helpers`; `test_accessories_end_to_end` (the counts, rows and records add up, traceability, rerun identical, `--stage transform` identical).

**Done when:** a real run gives every success criterion above.

## Phase 5 — Acceptance

- [ ] Real runs of both pipelines on the April 2026 file; numbers recorded as the KIA baseline in `planning/README.md`.
- [ ] A person checks 20 exported rows against the Kia file and the catalogue (part, vehicle, trim, year, model number, hours, French text).
- [ ] `ARCHITECTURE.md`, `README.md` (how to run), `db/README.md` and `CHANGELOG.md` written for KIA.
- [ ] Status → `Built — in user testing`; you sign off → `Completed`.

---

## Open items (carried into `planning/open_items.md`)

| ID | Item | Owner |
|---|---|---|
| 001-C1 | Four catalogue items no public source confirmed: Carnival HEV 2027 LX, EV5 2027 GT, EV9 2027 6P/7P packages, Niro EV 2026 Wind+ | User |
| 001-K1 | Questions for Kia (design section 9): Telluride / EV6 2026 parts, gas Sorento 2026–2027, hours for 17 parts, the five trim / year ranges, `SP751V` – `SP756V` | User |
| R-22-Q1 | `DOF14AC200RBQ` (Excel row 2148): English 6P, French 7P, the mirror of `DOH14AP100`. Confirm whether it is 6-passenger, then enable C-002 | User |
| R-22-Q2 | The April file's row 2147 (`DOH14AP100`) was edited by hand (EN and FR description). Restore the file as received and let C-001 fix it, or accept hand edits? The acceptance counts depend on it (R-11 pair kept or removed) | User |
| R-24-Q1 | Two records with the same fitment but a different price, cost or labour: keep both, or report as a conflict? None in the April file | User |
| R-10 | Ask Kia: rows 872 and 949 list `X-Line Limited` twice; is another trim missing? | User |
| 001-F4 | Mark finding F4 closed in the rules and findings once the lookup replaces the notebook's text search | Build, Phase 4 |

## Risks

| Risk | Effect | Handling |
|---|---|---|
| The next accessory file has new trim spellings | `ACCESS_LOOKUP_TRIM_UNKNOWN`, parts without vehicles | Flagged with the text; fixed in `keywords.yaml` or `accessory_readings`, never guessed |
| On 2027-01-01 the window moves to 2026 | 2025 records and vehicles drop out; the baseline changes | Expected (001-D1). The baseline is recorded with its run date |
| Copied modules drift from VW | Fixes in VW don't reach Kia | Each copied file names its VW source; a later idea can merge them once VW leaves user testing |
| The analysis notebook's kernel runs pandas 2.2.2, the default Python pandas 3 | Code that works on one fails on the other (e.g. the `expand_trims` "Boolean array expected" error on 2.2.2) | Notebook functions and the pipeline are tested on both versions before they're called ready |
| A working copy of the source file is edited by hand | Results can't be reproduced from Kia's file; the edit isn't logged | Source files stay as received; fixes go in `corrections.yaml` (R-22). Open case: R-22-Q2 |
| Stage 2 is run on an old clean file | The export misses a config change made to stage 1 | The clean file's run id and config version are in the stage 2 log; a config change after it gives a warning |

## Decision log

| Date | Decision |
|---|---|
| 2026-12-23 | Plan written from the approved idea (001-D1 – 001-D10, 001-D3b). |
| 2026-12-24 | Corrections layer added (R-22): `config/corrections.yaml`, `correction_helpers.py`, step 4 of stage 1. Placeholder `TBD` part numbers excluded there (X-001); comment-TBD records stay quarantined. |
| 2026-12-24 | Corrections prototype for the analysis notebook: `corrections.py` (dict-driven, one function per action) and `tests/test_corrections.py` (20 tests, pass on pandas 2.2.2 and 3.0.5). Phase 3's `pipeline/correction_helpers.py` starts from it, with the dict moved to `config/corrections.yaml`. Found while testing: the notebook's `remove_duplicates` resets the index, which shifts `source_row` once records are excluded; the pipeline never renumbers rows. |
| 2026-12-29 | Analysis notebook updated and run end to end on pandas 2.2.2 and 3.0.5, no errors. Changes: `filter_by_year` added (R-23), applied with 2025+ on `yearly_df` after `expand_years` (moved there the same day from right after loading, Pax M.: one year per row, fewer ways to go wrong); `expand_trims` drops repeated trims within a record and tags the kept row (R-10 changed: also reported); its pandas 2.2.2 error fixed; `remove_duplicates` no longer resets the index (G-08). |
| 2026-12-29 | Rules added from the analysis: G-08 (source row kept), R-23 (year window), R-24 (same fitment from two records, layered), R-25 (`+` is part of a trim name). Phase 3 and Phase 4 tasks and message codes updated. Open: R-22-Q2, R-24-Q1. |
