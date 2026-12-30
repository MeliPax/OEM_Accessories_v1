# 002 — Kia: data export and reports

**Status:** Approved and built in the analysis notebook (2026-12-30). Rules: R-30 in `KIA_DATA_RULES.md`.
**Scope (Pax M., 2026-12-30):** a **set of functions in the analysis notebook** that build the export from the data the notebook already has. No pipeline code, no config blocks, no data from outside the notebook run.
**Inputs (all in the notebook):** `accessory_skus_df`, `not_attached_df`, `qa_report` (R-29); `audit` (R-26); `vehicle_parts_df`, `yearly_df`, `raw_cleaned_df`, `raw_data_filtered_converted_types`; `veh_catalogue_window`; the year-fix columns (R-06).

**Decisions (Pax M., 2026-12-30):**
- **One file** holding the data sheets and the report sheets; sheet names descriptive and clear.
- **`Variant` = option (c):** like VW, plus interior / colour in a standard spelling.
- **Missing labour hours:** one request per part, plus a pre-filled detail sheet by model and trim.

---

## 1. One file, three readers

`source_code/KIA/output/kia_accessories_<YYYYMMDD_HHMMSS>.xlsx` (the folder is git-ignored, as for VW). The run id is the file name; it is a parameter so a rerun can be compared.

| Sheets | Reader | Job |
|---|---|---|
| `Run Summary`, `QA Checks`, `Parts Coverage by Trim`, `Review - …` | Us | Check the run, review the issues, record decisions |
| `Kia Requests - Overview`, `Kia - …` | Kia | Fill in what's missing, answer the questions, send it back |
| `Data - <vehicle>` | Whoever loads the accessories | Rows ready to use: one part on one vehicle (model number) in one year |

**The principle behind the reports:** list **causes, not rows**. In the April run:
- 1,027 rows on vehicles that aren't sold come from **7** causes (a whole year, or one trim);
- 1,255 rows without labour hours come from **18** parts.

Each report shows the cause first, with the affected rows on a detail sheet (filter on the id).

**Every row that isn't exported is counted under exactly one cause:** its first blocking reason, in this order: placeholder part number → no trim → not in the catalogue → missing labour hours → missing French description. So Kia isn't asked for labour hours on a vehicle that isn't sold.

---

## 2. Data sheets (VW layout)

- **A1. One sheet per vehicle, all its years** (vehicle = model + submodel read through the config). `Sportage` 2025 and `Sportage PE` 2026 share `Data - Sportage`. 19 sheets: Carnival, Carnival HEV, EV4, EV6, EV9, K4, K4 Hatchback, Niro, Niro EV, Niro PHEV, Seltos, Sorento, Sorento HEV, Sorento PHEV, Soul, Sportage, Sportage HEV, Sportage PHEV, Telluride.
- **Columns** (001-D7): `Part` (written as text), `ModelName`, `Description`, `DescriptionFR`, `Price`, `Hours`, `Comments`, `CommentsFR`, `Variant`, `Year`, `Model`. Sorted by part (as text), year, model number.
- **A2. `Variant` (option c):** the catalogue line read through the config: trim, package, appearance package, seating, transmission, drivetrain, body style, interior, exterior colour. A package is written `<name> Pkg`.

| Year | Catalogue line | Variant |
|---|---|---|
| 2025 | X-Line Limited (Black Int.) | X-Line Limited Black |
| 2026 | X-LINE Limited (BLK Int) | X-Line Limited Black |
| 2026 | X-LINE Limited (Brown  Int) | X-Line Limited Brown |
| 2025 | Sportage PHEV SX AWD w/Red Interior | SX AWD Red |

---

## 3. Report sheets (internal)

**`Run Summary`**
- The run: id, date, input files, model years, overall QA.
- A sheet guide, with links.
- **B1. Where the rows went:** records read → copies removed → year rows → trim rows → each blocking reason (negative, linked to its sheet) → trim rows exported → data rows written. It adds up (checked).
- **B2. Health by vehicle:** years, parts, model numbers, data rows, trim rows not exported, catalogue trims with no parts, number of causes, the vehicle's main issues (e.g. *Telluride: year not in catalogue: 403 rows*), link to its data sheet. Status: `OK` / `Check` / `Action needed` (data missing: labour, French, trims).

**`QA Checks`:** the `qa_report` checks (R-29) and the export checks, failures first.

**`Parts Coverage by Trim`**
- **B3. Vehicle × variant × year grid** with the number of parts. **0** (highlighted) means the trim is in the catalogue but no accessory lists it; **—** means it isn't in the catalogue that year. Only years that have accessories.

**`Review - Issues by Cause`: one line per cause**
- **C1.** Sorted by severity (error, warning, info), then rows not exported. Columns: priority, cause id, category, severity, who acts (`us` / `Kia`), vehicle, cause, records, parts, trim rows not exported, suggested action, Kia request sheet (link); then `Decision` (drop-down: `Accept` / `Ask Kia` / `Correct` / `Ignore`), `Reviewed by`, `Notes`.
- Causes: placeholder part numbers (`TBD-`), records without trims (`NT-`), vehicles not sold (`NS-`), missing labour hours (`LAB-`), missing French (`FR-`), trims with no accessories (`TWP-`), repeated trims (`RT-`, R-10), reversed years (`YR-`, R-06), conflicting values (`CF-`, R-24), description variations (`DV-`), catalogue model numbers (`CAT-`, R-18 / R-26), trims merged (`MRG-`, R-29), identical copies removed (`CP-`, R-11).
- **C2. `Review - Affected Rows`:** every record or row behind each cause, with its cause id. Columns: Excel row in Kia's file, part, description, model as Kia writes it, year, trim, detail.

---

## 4. Requests for Kia (sheets in the same file)

**`Kia Requests - Overview`:** one line per section, with what we need, the number of requests and a link. Empty sections show 0 and have no sheet.

**One sheet per section,** with a title and an instruction line above the table. The request id is the cause id in the Review sheet. Kia's fill-in columns are shaded and come last, with drop-downs where the answer is a choice. Records are identified the way Kia knows them: part number, Excel row, model and trim as written in their file.

| Sheet | One request per | Kia fills in | April |
|---|---|---|---|
| `Kia - Missing Labour Hours` (D1) | **part**, with every model and trim it fits, years, Excel rows, and known hours elsewhere in the file (D2) | `Same hours on every model and trim? (Yes/No)`, `Labour hours`, comments | 18 |
| `Kia - Labour Hours by Trim` | part + model + trim (pre-filled) | `Labour hours`, when hours differ | 874 lines |
| `Kia - Missing French Desc.` | part | `Description (FR)` | 1 |
| `Kia - Records Without Trims` | record | `Applicable trims` | 4 |
| `Kia - Placeholder Part Numbers` | record | `Part number to use` | 5 |
| `Kia - Repeated Trims` | record | `Missing trim (if any)` | 2 (rows 872, 949) |
| `Kia - Reversed Year Ranges` | record | `Confirmed? (Yes/No)` | 1 |
| `Kia - Vehicles Not Sold` (D3) | model + year (whole year), or model + year + trim | `Answer` (drop-down), details | 7 causes; e.g. Telluride 2026 (83 parts), Sportage PHEV 2025 `EX` (78 parts; R-26-Q1) |
| `Kia - Not Sold, Parts List` | affected row (detail of the previous sheet) | — | 1,027 rows |
| `Kia - Trims Without Accessories` | catalogue trim + year | `Accessories that fit (part numbers)` | 3 (Sportage HEV/PHEV EX Premium) |
| `Kia - Conflicting Values` (R-24) | part + vehicle | `Correct values` | 0 today |

- **D2. Hints.** Where the same part has hours on another vehicle or year in the whole file, the request shows it: "*0.2 h: EV4 (2026)*". Kia then confirms rather than searching.
- **The catalogue model-number warnings** stay in our Review sheet: the catalogue doesn't come from Kia's accessory file.
- **Values we corrected** (the corrections layer, R-22) get a section once the notebook applies `corrections.py`; it doesn't today.

---

## 5. Notebook functions

Pure functions: DataFrames in, DataFrames out. One writer turns them into the file.

They live in the `kia_analysis` package (since 2026-12-30), which the notebook imports: `kia_analysis/export_tables.py` builds the sheets, `kia_analysis/export_workbook.py` writes the file. The notebook's other functions are in the same package (cleaning, vehicle_names, lookup, profiling, expand, vehicles, attach).

| Function | Returns |
|---|---|
| `add_vehicle_and_variant(df)` | adds `vehicle` (sheet name) and `Variant` |
| `build_data_sheets(view)` | `{vehicle: DataFrame}` in the export columns |
| `build_causes(…)` | the cause table (one line per cause) and the affected-rows table |
| `build_data_requests(causes, affected, not_attached, all_records)` | `{sheet: (title, instructions, table, fill-in columns, drop-downs)}` |
| `build_coverage(view, catalogue_window)` | the vehicle × variant × year grid |
| `build_summary(…)` | the row flow and health-by-vehicle tables |
| `write_report_workbook(path, layout)` | writes the file: Excel tables, header frozen, filters, widths, part and model numbers as text, shaded fill-in columns, drop-downs, sheet links, highlighted 0 cells |
| `export_accessories_report(…)` | runs the above, adds the export checks to the QA sheet, writes the file, returns its path and the sheets |

**Export checks** (in the `QA Checks` sheet):
- data rows = `accessory_skus_df` rows;
- every row not exported is counted under exactly one cause;
- the row flow adds up;
- every Kia request id is a cause in the Review sheet;
- coverage zeros = trims with no accessories;
- every vehicle name fits a sheet name (31 characters).

**Tested (2026-12-30):** full notebook run on pandas 2.2.2 (nbclient) and 3.0.5 (FutureWarning as error), 0 errors. The two workbooks are identical apart from the run id. Read back: part numbers stored as text, data sheets sorted, all sheet links resolve.

---

## 6. Later (needs data the notebook doesn't have)

- **D4. Reading Kia's answers back:** a returned file's request sheets become `corrections.yaml` entries (verified by Kia, dated), applied and logged like C-001.
- **E. Change report against the previous run:** new parts, removed fitments, price and labour changes since last month.
- **Pipeline port:** the functions move to `pipeline/`, with an `export:` / `reports:` config like VW's.
