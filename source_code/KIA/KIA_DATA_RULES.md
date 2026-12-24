# Kia accessories: data transformation and business rules

The confirmed rules for processing the Kia accessory file (`KIA <yyyymm> Accessories Application Chart.xlsx`, sheet `Accy List`) into clean, vehicle-level accessory records. The automation script implements exactly these rules; anything not listed here is not done.

Findings behind each rule, with example records: [finding/notes_dump.md](finding/notes_dump.md). Finding IDs (A1, A4…) refer to that file.

**Status of each rule**

| Status | Meaning |
|---|---|
| **Confirmed** | Decided by the business owner. Implement as written. |
| **To confirm** | Detail drafted to make a confirmed rule workable. Check it, then mark it confirmed. |
| **Open** | Not decided yet. See [Open items](#12-open-items). |

Rules marked **(all OEMs)** apply to every OEM pipeline, not only Kia.

---

## 1. General principles

| ID | Rule | Status |
|---|---|---|
| G-01 | **Nothing is dropped silently.** Every record either reaches the output or is set aside as a DQ issue with a reason. **(all OEMs)** | Confirmed |
| G-02 | **Every change to a value is logged**: source row, column, old value, new value, rule ID, and the record the new value came from. **(all OEMs)** | Confirmed |
| G-03 | **Limits and choices live in the config**, not in code: allowed values, numeric ranges, model availability, how blank trims are read. **(all OEMs)** | Confirmed |
| G-04 | **Essential columns must have a value.** A blank one is filled only under the fill rules in section 3. If it can't be filled, the record is *incomplete* and goes to the DQ issues. **(all OEMs)** | Confirmed |
| G-05 | **Checks run in order of importance**: unique/identifying columns first (part number), then description, then numeric columns. A record is reported against the most important column that fails. **(all OEMs)** | Confirmed |
| G-06 | **The original values are kept** next to every corrected or filled value, so each change can be audited. **(all OEMs)** | Confirmed |
| G-07 | **Case is ignored in every comparison**: matching records (R-02), duplicate checks (R-10, R-11), model and trim lookups against the config (R-07), and column names. Only the comparison ignores case; the values themselves are not changed. **(all OEMs)** | Confirmed |

### Essential columns, in check order (G-04, G-05)

| Order | Column (source name) | Renamed to | Type | Status |
|---|---|---|---|---|
| 1 | Part Number | `part_number` | identifier | Confirmed |
| 2 | Accessory Description (EN) | `description_en` | text | Confirmed |
| 3 | Accessory Description (FR) | `description_fr` | text | Confirmed |
| 4 | Model | `model` | text, validated against config (R-07) | To confirm |
| 5 | Model Year From / Model Year To | `model_year_from` / `model_year_to` | whole number | To confirm |
| 6 | Suggested Base Retail Price | `MSRP` | number | To confirm |
| 7 | Dealer Cost | `dealer_cost` | number | To confirm |
| 8 | Suggested Labour Hours | `Labour_hours` | number | Confirmed |

**French columns are essential** (decided 2026-12-01): a French column is essential wherever its English counterpart is. Today that's `description_fr`; 1 row is blank (finding B3) and becomes a DQ issue unless R-02 can fill it.

*To confirm:* rows 4 to 7 come from the notebook's `not_null` rule.

---

## 2. Reading the file

| ID | Rule | Finding | Status |
|---|---|---|---|
| R-01 | **Part numbers are read as text**, never as numbers. Allowed characters are letters, digits, `-` and `_`. Purely numeric part numbers (e.g. `9999711002`) are valid. No length rule for now; the config keeps a place for one. **(all OEMs)** | A6, A7 | Confirmed |
| R-01a | **Part number values are never changed.** No padding, trimming of suffixes, case change or reformatting. A part number that breaks a rule is reported, not fixed. **(all OEMs)** | A7 | Confirmed |
| R-01b | **Each part number rule (type, character pattern, length) is defined in the config with its own `enforce` flag.** When the flag is on, a part number that breaks the rule is a DQ issue; when it's off, the rule isn't applied. **(all OEMs)** | A7 | Confirmed |

```yaml
columns:
  part_number:
    rules:
      dtype:   {value: str,                 enforce: true}
      pattern: {value: '^[A-Za-z0-9_-]+$',  enforce: true}
      min_length: {value: null,             enforce: false}   # open: decide later
      max_length: {value: null,             enforce: false}
```

---

## 3. Filling blank essential values

### R-02 Fill a blank value from the same part elsewhere in the file (all OEMs) — Confirmed

A blank essential value (first case: `Labour_hours`) may be filled from another record in the same file **only if both records are the same part on the same vehicle**:

| Column | Must match | Notes |
|---|---|---|
| Part Number | exactly | |
| Vehicle | **same model + submodel, read through the config** (`models.yaml`, `keywords.yaml`) *(updated 2026-12-22, 001-D3)* | `EV6 PE` = `EV6`, `Sportage PE` = `Sportage`, `Sorento HEV PE` = `Sorento HEV`; `Sportage HEV` is not `Sportage`. Labour differs by vehicle for the same part (finding A2), so a different vehicle never counts. |
| Trim | **the same standard trim** *(changed 2026-12-23, 001-D3b; was "at least one in common")* | The fill runs on trim rows (one row per record and trim), after the trims are exploded. Trims read with `keywords.yaml`, so `EX Prem` = `EX Premium`; trim, package and drivetrain must all be equal. A trim the source record doesn't list gets nothing. |
| Model year | not required | The **whole file** is searched, also outside the year window: older records of the same vehicle are often the only ones with hours. |
| MSRP | exactly | |
| Dealer Net (`dealer_cost`) | exactly, **if both records have a value** | If either is blank, this column is skipped. |
| Description | **not required to match** | Descriptions are typed by hand at the source and vary (finding B1), so a different description is treated as a *variation* of the same part. |

How it's applied:

1. Find the records that match under the table above and have a value in the blank column.
2. If they all have **one value**, fill it in, tag the record `filled_from_matching_record`, and log the change (G-02): source row, old (blank), new value, and the record(s) it came from.
3. If they have **different values**, don't fill. The record is incomplete: DQ issue `fill_conflict`. *(To confirm.)*
4. If **nothing matches**, don't fill. The record is incomplete: DQ issue `missing_<column>`.

**Effect on the April 2026 file:** 310 rows have no labour hours (all years). Under the first version (same model text) none could be filled.

**Updated 2026-12-23 (001-D3b, on trim rows):** 884 trim rows (211 records) in the window have no hours. **3 are filled**: `CVF40AK020` (`EV6 PE`) Land AWD, Land AWD GT-Line Pkg and Wind RWD take 0.3 h from `EV6` 2024 (row 2087), which lists those trims. Its other 3 trims (Light RWD, Premium and GT-Line Limited packages) stay blank, so the record is **partial**. 881 rows are set aside.

**Updated 2026-12-22 (2025+ window, vehicle read through the config):** 211 records (18 parts) have no labour hours. **1 is filled:** `CVF40AK020` (`EV6 PE`, row 2140) takes 0.3 h from `EV6` 2024, row 2087. The other **210** (17 parts: 16 wheel items, 2 comfort items) have no hours on any record for their vehicle. They are set aside as DQ issues `missing_labour_hours`, and the hours must come from Kia. Plan and tests: [001_kia_pipeline_design.md](planning/ideas/001_kia_pipeline_design.md), section 5.

### R-03 Description fill (all OEMs) — Confirmed

A description is changed **only when it is blank**, and then only from a matching record under R-02. A description that has a value is never updated, even if other records for the same part word it differently.

### R-04 What is incomplete (all OEMs) — Confirmed

A record whose essential value is still blank after R-02 is **incomplete**. It's reported under the most important failing column (G-05) and kept out of the clean output.

*Updated 2026-12-23 (001-D3b):* for labour hours this is decided per **trim row**, after the fill. A record whose rows are all blank is set aside whole; a record with some rows filled is **partial**: its filled rows are exported, the others are set aside, and the DQ report lists the record as partial with the trims missing hours.

---

## 4. Value checks

### R-05 Numeric ranges come from the config (all OEMs) — Confirmed

Each numeric column has an acceptable range in the config. A value outside it is a DQ issue. The 4.0 h labour value on `DL131ADX01` (finding A3) **is valid**; the range must allow it.

```yaml
columns:
  Labour_hours:    {min: TBD, max: TBD}   # 4.0 must pass
  MSRP:            {min: TBD, max: TBD}
  dealer_cost:     {min: TBD, max: TBD}
  model_year_from: {min: TBD, max: TBD}
  model_year_to:   {min: TBD, max: TBD}
```

**To be determined.** The structure is confirmed; the values will be set later. Points to think about when setting them:

- **Lower limits:** is 0 a valid labour time (a part with no installation)? Is a 0 price ever valid?
- **Upper limits:** a fixed ceiling per column, or one based on the history of the file (e.g. flag anything far above the usual range for review)?
- **Between columns:** must `dealer_cost` be at or below `MSRP`?
- **Precision:** how many decimals are allowed (labour in tenths of an hour, prices in cents)?
- **Years:** a fixed earliest year, and a latest year relative to the current year (e.g. current year + 2)?
- **Severity:** is a value out of range always a DQ issue, or a warning for some columns?

### R-06 Year range (all OEMs) — Confirmed that it's corrected; detail to confirm

`model_year_from` must be on or before `model_year_to`.

| Case | Action | Status |
|---|---|---|
| Both years are valid whole numbers within the config range, and *from* is after *to* | **Correct it:** swap the two values, keep the originals, tag `years_swapped`, and log the change. Example: row 368, `000KCPENCR5`, 2025–2023 becomes 2023–2025 (finding A8). | Confirmed |
| A year is blank, not a number, not a whole number, or outside the config range | **Don't correct.** Isolate the record as DQ issue `invalid_year`. | To confirm |
| The range covers more years than the config's maximum span | Isolate as DQ issue `year_range_too_long`. | To confirm |

### R-07 Model availability (all OEMs) — Confirmed: critical check

Every record's vehicle is checked against the **model availability config**, which lists the vehicles the OEM actually offers: the valid model names and the years each is available. **A record may only refer to offered vehicles.**

- A model **not in the config** is a **critical** DQ issue: the record is isolated and not processed further.
- A record that refers to a **model year not offered** for its model is a DQ issue. Each year is checked after the year expansion, so only the years that aren't offered are reported. Example: row 183, `R5F03AP400` Sorento PE 2021–2025 (finding A9); 2021 to 2023 are reported if the config offers Sorento PE from 2024 only. *(Confirmed 2026-12-01.)*
- Models that are alike (e.g. `Sorento` and `Sorento PE`) **can have overlapping years.** Overlap between alike models is not an error. Each record keeps its own model identity from the data.
- The same check will apply to **trims** once the config lists the trims offered per model and year. That depends on the trim decisions still open (C1 to C3).

```yaml
model_availability:        # one entry per model name as written in the source
  Sorento:     {years: [2021, 2023]}
  Sorento PE:  {years: [2024, 2026]}
  Sorento HEV: {years: [2022, 2024]}
  # ...
```

---

## 5. Trims and orphaned records

### R-08 Blank trims: what they mean is set in the config (all OEMs) — Confirmed

A record with **no trim in any trim column** either applies to every trim of the model, or is a data quality issue. Which one is a per-OEM business decision, recorded in the config:

```yaml
trims:
  blank_trims_mean: data_issue      # data_issue | all_trims_of_model
```

- `data_issue`: the record is reported as DQ issue `orphaned_record` (no vehicle attached) and kept out of the clean output.
- `all_trims_of_model`: the record is expanded to every trim of the model in the model availability config, and tagged `trims_assumed_all`.

**Kia setting: `data_issue`**, with the exception in R-09.

### R-09 Kia: TBD / in-development records are warnings, not DQ issues — Confirmed

A Kia record that is **TBD** (to be determined) is reported as a **warning**, not a DQ issue. A condition in the config catches these records. It looks at:
- the part number: a placeholder such as `TBD` (finding A5);
- the comments: wording such as "In development", "To be confirmed" or "ETA TBD".

Matching ignores case (G-07).

**Decided 2026-12-22 (001-D4):** TBD records are **quarantined**: not exported, listed as data warnings in the review file. April 2026, 2025+: 6 records, namely 5 placeholder part numbers and `R0F17AP110` (Carnival HEV, comment `ETA TBD`).

**Changed 2026-12-24 (Pax M.): the two kinds are handled differently.**
- **Placeholder part number** (`TBD`): not a real part, so not legitimate data. The record is **excluded** by the corrections layer (R-22, exclusion `X-001`), before the duplicate check and the labour backfill. It is counted and listed in the run log, not reported as a data warning. Why so early: a placeholder has no identity, so three different `TBD` parts look like one part. They would be compared as copies, flagged as the same part on the same vehicle, and could give each other labour hours. April 2026: 5 records, all K4 Hatchback 2026 (cargo tray, cross bars, window visor, block heater, mud flaps).
- **TBD wording in a comment** (`ETA TBD`): the part is real but not ready. It stays **quarantined** as a data warning, as decided in 001-D4, and comes back once Kia removes the wording. April 2026: 1 record, `R0F17AP110`.

```yaml
tbd_records:
  severity: warning
  part_number_values: ["TBD"]
  comments_column: comments_en
  comments_contain: ["in development", "to be confirmed", "eta tbd"]
```

*To confirm:* TBD records are kept out of the clean output (so no part is uploaded as `TBD`) and come back in once Kia gives a real part number.

**Effect on the April 2026 file:** 8 records have no trims (finding A4).
- 2 are in development (`TBD` cargo tray and mud flaps on K4 Hatchback 2026, rows 2273 and 2293): **warnings**.
- 6 are **DQ issues**: `DWH46AP000` ×4 on Sportage HEV/PHEV, `000AM481004` on Stinger, and `9999611001` on Stinger.

### R-10 Repeated trim in one record: remove before expanding (all OEMs) — Confirmed

Before a record is copied once per trim, its list of trims is cleaned: a trim that appears more than once is kept **once**. This is treated as a copy error. It's tagged `duplicate_trim_removed` and logged; it is not a DQ issue.

- Trims count as the same when they're identical after removing leading, trailing and double spaces, **ignoring case** (G-07): `LX` and `lx` are the same trim. The first spelling is kept.
- Examples (finding A10): rows 872 and 949, `DWF21ACA00CA`, `X-Line Limited` twice; row 2426, `H9H22AP100`, `LX` twice.

---

## 6. Duplicate records

### R-11 Remove repeated records at every key step (all OEMs) — Confirmed

Repeated records are removed **after each key transformation step**:
1. after reading the file;
2. after the year expansion (one row per year);
3. after the trim expansion (one row per trim).

- A record is a repeat when **every column is identical** to an earlier record, ignoring case (G-07). The first is kept, the repeat is removed, and the removal is logged with both source rows.
- **Records that differ only in description are kept as they are.** Neither description is changed (R-03). Both records are **tagged `description_variation` and reported in the DQ report**, so someone can check them. Example (finding A11): `DOH14AP100` EV9 2024–2026, `COMPLETE ASSY-CARPET MATS (7P)` and `CARPET MATS (7P)`, rows 2147 and 2150. Both stay.

---

## 7. Descriptions, translations and text

### R-12 Descriptions are never corrected (all OEMs) — Confirmed

A description that has a value is **never changed or checked for wording**, even when the same part has different descriptions on different records (finding B1). A blank description is only **filled**, under the fill rules (R-02, R-03).

### R-13 Translation correctness is out of scope — Confirmed

This project checks only that a French value **is present** (French columns are essential, G-04). It does **not** check whether a translation is correct or consistent:
- the same English description with different French translations (finding B2) is left as it is;
- category / group names that don't map one-to-one between English and French (finding B4) are left as they are.

Translation quality will be handled in a later project.

### R-14 Text values are processed as they come (all OEMs) — Confirmed

No general text formatting is applied (no case change, no space, dash or quote clean-up; finding B5). A value is changed **only by a transformation defined in this document**. Comparisons still ignore case (G-07); that affects only how values are compared, not the values written out.

### R-15 Comments are optional per record; an empty comment column raises a flag (all OEMs) — Confirmed

- Comment columns (`comments_en`, `comments_fr`) are **optional** for a record: a blank comment is not an issue. Their content is not used for now (finding D1), except to catch TBD records (R-09).
- **Column completeness check:** the config sets a minimum share of filled values for a column. If a column falls below it (for example, the whole comment column is empty), the file raises a **DQ alarm** for that column.

```yaml
column_completeness:          # minimum share of records with a value
  comments_en: {min_filled: 0.20, below: warning, empty: issue}
  comments_fr: {min_filled: 0.20, below: warning, empty: issue}
```

**Decided 2026-12-23 (001-D8):** 20% is the acceptable benchmark. A comment column below 20% filled raises a **warning**; a completely empty comment column is a **DQ issue**. Comments are 32% filled today. *To determine:* which other optional columns get a threshold.

---

## 8. Trims, models and aliases

### R-16 Alias tables for trims and models (all OEMs) — Confirmed

An **alias table** maps every name written in the data to one standard name, so the same trim or model written differently (finding C1: `EX Prem` / `EX Premium`, `GTL` / `GT-Line`, `Pkg` / `Pack`) is treated as one. It applies to trim names, model names and any other name used for matching. The source value is kept; the standard name is added next to it (G-06).

```yaml
aliases:
  trims:
    GT-Line:    ["GTL", "GT Line"]
    EX Premium: ["EX Prem"]
  models:
    Sorento Hybrid: ["Sorento HEV"]
```

### R-17 A trim with a package is a valid trim — Confirmed

Package values in the trim columns (e.g. `Land AWD GT-Line Pkg`; finding C3) are **valid trims**: the trim plus its package identifies the vehicle exactly. They're kept as trim values, standardized only through the alias table (R-16).

---

## 9. Vehicle catalogue and matching

### R-18 Catalogue duplicates are deleted — Confirmed

Each catalogue line is one vehicle SKU. A model number points to one unique vehicle, so a vehicle is identified by **`Description` + `ModelNumber`** (case ignored, G-07). `Style_ID`, `Package` and the other columns are not used to identify a vehicle or to attach model numbers.

Lines with the same description and model number are duplicates: the first is kept, the others are deleted (finding F1: the April catalogue is the same 868 vehicles listed twice). This runs after the year window.

| Catalogue, 2025+ | Lines |
|---|---|
| Read | 752 |
| After exact copies removed | 376 |
| After description + model number duplicates removed (2 K4 Hatchback 2026 lines that differ only in `Style_ID`) | **374** |

After this step, a model number with more than one description or more than one year is a DQ issue. None today in 2025+. (Before 2025 the same number is reused across years, e.g. `Sedona LX FWD` 2019–2021; those years are outside the window.)

A description can have several model numbers (108 in 2025+, e.g. `7GW5YCZ7ZGG097` and `7GW5YCZ7ZBS0GG097`). Each is its own SKU, and all of them get the description's parts.

### R-19 Catalogue description is decomposed into model and trim — Confirmed

The catalogue's `Description` (e.g. `Sorento Hybrid EX AWD`) is split into **model** and **trim** (finding F2). In the full product this is done by the **model fetch module**, which manages the model catalogues as a separate service; the Kia script uses its output.

### R-20 Catalogue name differences are resolved by the keyword structure — Confirmed

Typos, case and spelling differences in catalogue model names (finding F3: `Sortento`, `NIRO`, `Hybrid` vs `HEV`) are resolved through the **semantic keyword structure** (keyword definitions per model) and the alias tables (R-16), plus the transformations defined here. Source values are not edited.

### R-21 Coverage report: both directions (all OEMs) — Confirmed

Every run reports, within the years in scope:
1. **Catalogue vehicles that get no accessories.**
2. **Accessories that match no vehicle in the catalogue.**

These point to missing data and to the business questions to ask (are we missing data? which models, years or trims?). They're reported, not fixed.

Catalogue vehicles with no accessories are **information, not issues** (Pax M. 2026-12-23): the catalogue can be ahead of the accessory file. Today the accessory file has no 2027 data at all.

---

### R-22 Corrections layer: confirmed fixes of known source errors (all OEMs) — Confirmed 2026-12-24

Some source errors are known and confirmed by a person, but the source won't be fixed in time. They are corrected by **configuration, not code**, in `config/corrections.yaml`. Each entry is one confirmed fix, and the pipeline applies it with a small set of action functions.

**The rules:**
1. **Targeted, never global.** Every entry selects the records it fixes (`where`), for example by part number. A global "6P → 7P" would break the real 6-passenger parts: 4 EV9 parts legitimately say `(6P)`, such as `DOH14AP000` (CARPET MATS (6P)).
2. **Guarded.** An entry can require a condition on another column (`when`) and always states the value it expects to find (`find`). It changes a value only if that value is still there. Once Kia fixes the source, the entry stops matching and does nothing.
3. **Counted.** Every entry says how many records it must change (`expect`).
   - 0 matched → warning `ACCESS_CORR_NO_MATCH`: the source was fixed, or the file changed. Review the entry, and remove it if Kia fixed the data.
   - More than expected → issue `ACCESS_CORR_TOO_BROAD`, and **nothing is changed**: the selector is too wide.
4. **Keyed on content, never on the Excel row number.** Row numbers change between files; part number + model + current value don't.
5. **Originals kept, every change logged** (G-02, G-06): correction id, source row, column, old value, new value, reason, who confirmed it.
6. **Reported, not hidden.** The correction log is also the list of errors to send back to Kia.

**Actions** (one function each; the list can grow):

| Action | What it does | Example |
|---|---|---|
| `replace_text` | Replaces a whole-word text inside a value | `(6P)` → `(7P)` in `description_fr` |
| `set_value` | Sets the whole value | A wrong MSRP, once confirmed |
| `exclude` | Takes the record out, with its reason; counted in the reconciliation | Placeholder part number `TBD` (R-09) |

**Where it runs:** stage 1, right after staging and before the duplicate check (design, step 4). The column names are the pipeline's by then, and the originals are already kept. Corrections then reach every later step: two records that a correction makes identical are removed as copies; a corrected price is what the labour backfill compares; a corrected year range is what the year checks see. Generic rules (year swap R-06, repeated trims R-10, vehicle-file trim readings) stay in their own steps: they apply to any record that matches a pattern, while a correction is one confirmed fact.

```yaml
corrections:
  - id: C-001
    action: replace_text
    column: description_fr
    where: {part_number: DOH14AP100}
    when: {description_en: {contains: "(7P)"}}   # only while the English says 7-passenger
    find: "(6P)"
    replace: "(7P)"
    expect: 1
    reason: The French says 6P, but the part is the 7-passenger carpet mat (the 6P mat is DOH14AP000)
    verified_by: Pax M.
    verified_on: 2026-12-24

exclusions:
  - id: X-001
    action: exclude
    where: {part_number: {matches: "^TBD$"}}     # case ignored
    reason: Placeholder part number; not a real part (R-09)
    expect: any                                    # a pattern rule: counted, no fixed number
    verified_by: Pax M.
    verified_on: 2026-12-24
```

**April 2026:** C-001 changes 1 value (row 2145). X-001 excludes 5 records.

**Open (R-22-Q1):** row 2146, `DOF14AC200RBQ`, is the mirror case: English `CARPET MATS (6P)`, French `TAPIS DE PLANCHER (7P)`. Rows 2145 and 2146 sit next to each other, and their French descriptions look **swapped**. A second correction, C-002 (`(7P)` → `(6P)` on `DOF14AC200RBQ`), is drafted in `corrections.yaml` but commented out until confirmed.

**Related check:** a passenger count that differs between the English and French descriptions of a record (`6P` vs `7P`) is a DQ issue. It found these two records. Once a record is corrected, its issue becomes information ("corrected by C-001").

---

## 10. Out of scope for now

| Item | Finding | Decision |
|---|---|---|
| Translation correctness, category/group EN↔FR mapping | B2, B4 | Not checked (R-13). Future work. |
| Text formatting clean-up | B5 | Not done (R-14). |
| Content of comments (restrictions, dependencies, status) | D1 | Not used, except TBD detection (R-09, R-15). |
| Columns `PKG Code`, `New Part SOS`, `Outgoing Part Flag`, `Sell Down Flag`, `New or Updated Part`, `Focus List`, `MOS`, `Rolling 12` | E1–E5 | **Ignored** for now; how to use them will be decided later. Since they're ignored, their blanks and `#N/A` errors (E4, E5) are not reported. |

---

## 11. Processing order

| Step | What happens | Rules |
|---|---|---|
| 1 | Read the sheet with all columns as text, record the file name and Excel row number on every record; drop the ignored columns | R-01, section 10 |
| 2 | Clean column names; keep text values as they come; then apply the corrections and exclusions | G-06, R-14, R-22 |
| 3 | Remove repeated records; tag records that differ only in description | R-11 |
| 4 | Flag TBD comment records as warnings (placeholder part numbers are already excluded in step 2); check column completeness | R-09, R-15 |
| 5 | Validate the part number (enforced rules only), then the descriptions (EN and FR present), then the model (availability), then the years and numbers | G-05, R-01, R-05, R-07 |
| 6 | Correct the reversed year ranges | R-06 |
| 7 | Fill blank essential values from matching records; anything left blank is incomplete | R-02, R-03, R-04 |
| 8 | Handle blank trims (orphaned records or all trims) | R-08 |
| 9 | Expand by year, remove repeats, then check each year is offered for the model | R-11, R-07 |
| 10 | Remove repeated trims within each record, apply the trim and model aliases, expand by trim, then remove repeats | R-10, R-16, R-17, R-11 |
| 11 | Load the catalogue: remove duplicates, split description into model and trim (model fetch module) | R-18, R-19, R-20 |
| 12 | Match accessories to catalogue vehicles; write the coverage report in both directions | R-21 |
| 13 | Write the clean output, the DQ issues, the warnings, the alarms and the change log | G-01, G-02 |

---

## 12. Open items

Findings that still need a decision (details in [finding/notes_dump.md](finding/notes_dump.md)):

| Finding | Question |
|---|---|
| C2 | Trims used only once or twice for a model: review list? (none on 2025+ vehicles) |
| E6 | **Which price is the source of truth:** Accy List or the Q3 price change list? (only 2024-or-older parts today) |
| E7 | Use the `Notes` sheet (Kia's change log) to verify each new file? |
| E8 | Read all rows whatever the Excel filter / hidden state, and log hidden rows? |
| E9 | Are third-party products (TuxMat, remote starters, Fastco wheels, wipers) in scope? |
| F4 | Partial name matching: replaced by exact matching after the alias table (R-16)? |
| F5 | Accessory years the catalogue doesn't cover (2018 and older): out of scope? |

---

## 13. Decision log

| Date | Findings | Decision |
|---|---|---|
| 2026-12-01 | A1, A2 | Labour hours essential; fill only from the same part + model + MSRP (+ dealer net if present); descriptions may vary; otherwise incomplete (DQ issue). Check order: part number, description, numbers. |
| 2026-12-01 | A3 | 4.0 h is valid; numeric limits are set per column in the config. |
| 2026-12-01 | A4 | Meaning of blank trims set per OEM in the config. Kia: data issue, except in-development records, which are warnings. |
| 2026-12-01 | A6 | Part number accepts letters, digits, `-`, `_`; numeric part numbers are valid; no length rule yet. |
| 2026-12-01 | A8 | Reversed year ranges are corrected; invalid years are isolated as DQ issues (applies to all OEMs). |
| 2026-12-01 | A9 | Model validity comes from the model availability config (critical check); alike models may overlap years. |
| 2026-12-01 | A10 | Repeated trims in a record are removed before expanding (copy error). |
| 2026-12-01 | A11 | Repeated records are removed at every key step; records that differ only in description are kept unchanged. |
| 2026-12-01 | B3 | French columns are essential wherever their English counterpart is. |
| 2026-12-01 | A9 | A record may only refer to offered vehicles (config); a model year not offered is a DQ issue (row 183). |
| 2026-12-01 | A4, A5 | A config condition catches TBD records (placeholder part number or TBD/in-development comments): warnings. |
| 2026-12-01 | A10, A11 | Case is ignored in all column and data comparisons (G-07). |
| 2026-12-01 | A11 | Records that differ only in description are tagged and reported in the DQ report. |
| 2026-12-01 | A3 | Numeric limit values to be determined later; points to consider listed under R-05. |
| 2026-12-01 | A7 | Part number values are never changed; each part number rule is in the config with an enforce flag. |
| 2026-12-01 | B1 | Descriptions are never corrected or checked; only blanks are filled under the fill rules. |
| 2026-12-01 | B2, B4 | Translation correctness and EN↔FR category mapping are out of scope; only presence of French values is checked. |
| 2026-12-01 | B3 | Confirmed again: a missing French description is a data issue. |
| 2026-12-01 | B5 | No text formatting; values are processed as they come; only defined transformations are applied. |
| 2026-12-01 | C1 | Alias tables standardize trim names, model names and other matching names. |
| 2026-12-01 | C3 | A trim with a package is a valid trim. |
| 2026-12-01 | D1 | Comments ignored and optional per record; a column below its configured completeness threshold raises an alarm. |
| 2026-12-01 | E1–E5 | PKG Code, New Part SOS, Outgoing, Sell Down, New or Updated, Focus List, MOS, Rolling 12: ignored for now. |
| 2026-12-01 | F1 | Catalogue duplicates deleted; one record per vehicle. |
| 2026-12-01 | F2 | Catalogue description split into model and trim, by the model fetch module in the full product. |
| 2026-12-01 | F3 | Catalogue name differences resolved through the keyword structure and aliases; coverage reported both ways (vehicles without accessories, accessories without vehicles). |
| 2026-12-22 | F1 | A catalogue line is one vehicle SKU, identified by description + model number; `Style_ID` and `Package` not used. Duplicates on description + model number deleted: 374 lines remain in 2025+. Every model number of a description is attached. |
| 2026-12-22 | 001-D1 | Year window `current_year - 1` (2025 today), set in `config/pipeline.yaml` for the catalogue and the accessories. |
| 2026-12-22 | 001-D3, A1 | Labour backfill: same part on the same vehicle (model + submodel through the config), same MSRP (+ dealer cost), a shared trim, whole file searched; the rest set aside. |
| 2026-12-22 | 001-D4, A5 | TBD records (placeholder part number or TBD comment) quarantined and reported as data warnings. |
| 2026-12-22 | 001-D6, C1 | Vehicle identification and model number attachment come from the config (`config/vehicles/*.yaml`); draft for the user's review. |
| 2026-12-22 | 001-D6 review | Confirmed by Pax M.: Telluride 2026 and EV6 2026 not available; not offered in 2025: Carnival HEV SX, K4 EX Premium, Sorento HEV/PHEV LX, Sportage PHEV EX (`verified` entries). EV9 2025 accessory `GT` = Land w/GT-Line Pkg (`accessory_readings`). Gas Sorento 2026–2027 is a catalogue gap. Soul offered until 2025; Niro 2027 left open. EV4 `GTL Premium` is no longer read as GT-Line Limited: flagged for manual check. |
| 2026-12-22 | 001-D6 review | Confirmed by Pax M.: K4 Hatchback `GTL` = GT-Line Turbo and `GTL Limited` = GT-Line Turbo Limited (2026 vehicle list, same 8 model numbers as the catalogue); Seltos `SX Turbo` = SX. Turbo is kept only where a description or name states it, never inferred. |
| 2026-12-22 | 001-D7 | Export = VW's 9 columns plus the French columns `DescriptionFR` and `CommentsFR`. |
| 2026-12-23 | 001-D6 | EV4 accessory trim `GTL Premium FWD` = catalogue `GT-Line Limited FWD`, standardized during accessory cleaning with model / trim / year-specific instructions (`accessory_readings` in the vehicle file). |
| 2026-12-23 | R-21 | Catalogue vehicles with no accessories are reported as information, not issues. |
| 2026-12-23 | 001-D3 | Labour backfill plan approved. Open: run it on records or after the trims are exploded (001-D3b). |
| 2026-12-23 | 001-D5 | Exact trim + package; drivetrain only when named; colour ignored. |
| 2026-12-23 | 001-D8 | R-15 threshold 20%: below → warning; completely empty comment column → DQ issue. |
| 2026-12-23 | 001-D10 | VW's number checks; upper limits left empty. |
| 2026-12-23 | 001-D3b | Labour backfill runs on trim rows, in a separate transform stage: stage 1 cleans the whole file (record level), stage 2 explodes trims, fills, applies the year window, then sets aside. R-02 trim rule is now "same standard trim"; R-04 adds partial records. |
| 2026-12-24 | R-22 | Corrections layer: confirmed fixes in `config/corrections.yaml`, applied right after staging. C-001: `DOH14AP100` is 7-passenger; its French `(6P)` becomes `(7P)` (Pax M.). Open: C-002 for `DOF14AC200RBQ` (R-22-Q1). |
| 2026-12-24 | R-09 | Placeholder part numbers (`TBD`) are not legitimate data: excluded by the corrections layer (X-001), not quarantined. Comment-TBD records (`ETA TBD`) stay quarantined (001-D4). |
