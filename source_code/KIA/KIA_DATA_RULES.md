# Kia accessories: data transformation and business rules

The confirmed rules for processing the Kia accessory file (`KIA <yyyymm> Accessories Application Chart.xlsx`, sheet `Accy List`) into clean, vehicle-level accessory records. The automation script implements exactly these rules; anything not listed here is not done.

Findings behind each rule, with example records: [finding/notes_dump.md](finding/notes_dump.md). Finding IDs (A1, A4…) refer to that file.

**Row numbers** in this document are **Excel rows** of sheet `Accy List` (header on row 1). The analysis notebook's `source_row` is the pandas index, which is the Excel row − 2: Excel row 2147 is `source_row` 2145.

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
| G-08 | **Every row keeps its source row, from reading to output.** No step renumbers rows: filtering, removing copies and excluding records keep the original row number, and every row produced by an expansion (years, trims) carries the row of the record it came from. This is what makes G-02 possible. **(all OEMs)** *(Added 2026-12-29: the notebook's `remove_duplicates` reset the index, which shifted every later row by the number of rows removed before it.)* | Confirmed |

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

### R-23 Year window: which records and years are in scope (all OEMs) — Confirmed 2026-12-29

The data is limited to the model years in scope: a **minimum year** and an optional **maximum year** (none = no upper limit). The window itself is set in `config/pipeline.yaml` (001-D1: `current_year - 1`, so 2025 and later today).

| Case | Rule |
|---|---|
| A record's year range **reaches** the window | **Kept.** `2023–2025` is kept for a 2025 minimum: its 2025 is in scope. |
| A record's range is entirely outside the window | Removed from scope. Not an error, not reported. |
| The range is typed backwards (`2026–2024`) | Judged the right way round, so it isn't dropped by mistake. R-06 then swaps it. |
| A year is blank or not a number | **Kept**, and counted: the window can't judge it, and R-06 isolates it as `invalid_year`. Never dropped silently (G-01). |
| The years are expanded (one row per year) | Only the years **inside** the window are kept: the `2023–2025` record gives a 2025 row only. |

Filtering never renumbers rows (G-08).

**The filter runs after the years are expanded, never at load time** *(Pax M., 2026-12-29: "more logical… that way we minimize error")*. Each row is then one year, so the filter is a plain test on a single value:
- Only years in scope are kept. A 2023–2025 record gives its 2025 row and nothing else, with no partial ranges to clip.
- Reversed and invalid ranges have already been handled by R-06 and the year expansion, so the filter doesn't have to second-guess them.
- Every record is still read, cleaned and checked on the whole file first, so older records stay available as labour sources (R-02). Example: `CVF40AK020` (EV6 PE 2025–2026, row 2140) takes its hours from EV6 records for 2022–2023 (row 2016) and 2024 (row 2087). Filtering at load time would have removed both.

**Where:**
- **Analysis notebook:** `filter_by_year(yearly_df, MIN_YEAR, MAX_YEAR, from_col='Year', to_col='Year')`, right after `expand_years` on the fixed years. The function can also filter by a year range (`model_year_from` / `model_year_to`, overlap test) if a record-level filter is ever needed.
- **Pipeline:** stage 1 only tags the records that reach the window; stage 2 keeps the years in the window after the labour backfill (001-D3b, step 14).

**April 2026, minimum 2025, no maximum:** 6,963 year rows from 2,461 records; **2,543 kept** (2025 and 2026), 4,420 removed. After the trim expansion: 10,300 trim rows.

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

**Validated 2026-12-29 (Pax M., analysis notebook, issue `orphaned_no_trim`):** the records with no trims are genuinely missing their trim applicability. They are set aside and sent to Kia to advise. In the 2025+ window that leaves the 4 `DWH46AP000` records (Sportage HEV, HEV PE, PHEV, PHEV PE); the two Stinger records are older, and the two `TBD` records are excluded (X-001).

**Placeholder records in the output (Pax M., 2026-12-29):** records with part number `TBD` are ignored by the processing but **reported in the output**, in the list of excluded records, so Kia sees which parts still need a number.

### R-10 Repeated trim in one record: remove the copy, report the record (all OEMs) — Confirmed, changed 2026-12-29

Before a record is copied once per trim, its list of trims is cleaned: a trim that appears more than once is kept **once**. This is treated as a copy error. It's tagged `duplicate_trim_removed` and logged; it is not a DQ issue.

- Trims count as the same when they're identical after removing leading, trailing and double spaces, **ignoring case** (G-07): `LX` and `lx` are the same trim. The first spelling is kept.
- Examples (finding A10): rows 872 and 949, `DWF21ACA00CA`, `X-Line Limited` twice; row 2426, `H9H22AP100`, `LX` twice.

**Changed 2026-12-29 (Pax M.): the copy is still removed, but the record is also reported for review.** A trim typed twice may be a copy, or a slip that hides a trim that is missing from the list. Removing the copy silently would lose that question. So:

1. The trim is kept **once**, the first spelling and column (e.g. `trim_4`); the copy (e.g. `trim_6`) is removed. This guarantees one row per part, vehicle, year and trim within a record.
2. The kept row is tagged `duplicate_trim_removed` (what was done) and `duplicate_trim_in_row` (what to check), and the removed copy is logged with its trim column.
3. The record is listed in the DQ report as a **warning** with the question for Kia: *"Trim repeated in this record: is another trim missing?"* It is still processed and exported.

| Excel row | Part | Vehicle, years | Trim columns | In 2025+ |
|---|---|---|---|---|
| 872 | `DWF21ACA00CA` | Sportage PE 2026 | trim_3 X-Line, trim_4 X-Line Limited, **trim_6 X-Line Limited** | Yes |
| 949 | `DWF21ACA00CA` | Sportage 2023–2025 | trim_3 X-Line, trim_4 X-Line Limited, **trim_6 X-Line Limited** | Yes (2025) |
| 2426 | `H9H22AP100` | Rio/Rio5 2018–2022 | trim_1 LX, **trim_5 LX**, trim_6 S | No |

This removes the duplicate **within one record** only. The same part, vehicle, year and trim coming from **two different records** is a separate check (R-24).

*Prototype:* `expand_trims` in the analysis notebook, 2026-12-29. On the 2025+ years it drops 2 trim rows: Sportage PE 2026 (row 872) and Sportage 2025 (row 949).

---

## 6. Duplicate records

### R-11 Remove repeated records at every key step (all OEMs) — Confirmed

Repeated records are removed **after each key transformation step**:
1. after reading the file;
2. after the year expansion (one row per year);
3. after the trim expansion (one row per trim).

- A record is a repeat when **every column is identical** to an earlier record, ignoring case (G-07). The first is kept, the repeat is removed, and the removal is logged with both source rows.
- **Records that differ only in description are kept as they are.** Neither description is changed (R-03). Both records are **tagged `description_variation` and reported in the DQ report**, so someone can check them. Example (finding A11): `DOH14AP100` EV9 2024–2026, `COMPLETE ASSY-CARPET MATS (7P)` and `CARPET MATS (7P)`, rows 2147 and 2150. Both stay.

### R-24 The same fitment must come from one record (all OEMs) — Check confirmed; one case open

After the trims are expanded, each **fitment** (part number + vehicle + model year + standard trim, case ignored) should come from **one** record. When two or more records give the same fitment, the part would be listed twice for the same vehicle. The rows are flagged `same_part_vehicle_trim_in_other_row`. Copies inside one record are R-10's job; this check is across records.

**How to verify a flag:** put the flagged rows side by side, sorted by part, vehicle, year, trim and source row, and compare every other column. The notebook's summary table counts, for each fitment, how many records give it and which columns differ (`differs_in`).

The checks run in layers, from safest to the one that needs a person:

| Layer | The records… | Handling | Status |
|---|---|---|---|
| 1 | are identical in every column (case ignored) | One is kept; the copy is removed and logged (R-11) | Confirmed |
| 2 | differ **only in description** | Both kept, tagged `description_variation`, reported (R-11) | Confirmed |
| 3 | differ in **price, dealer cost or labour hours** | Open (R-24-Q1). Until decided: both kept, reported as a DQ issue for Kia | Open |
| — | share a **placeholder part number** (`TBD`) | Not a fitment: different real parts that look alike. Excluded before this check (R-09, X-001) | Confirmed |

**April 2026 (analysis notebook):**
- Before the corrections layer: 34 rows (16 fitments, 5 records). They came from two causes: the `DOH14AP100` description variants (layer 2, rows 2147 and 2150) and three different `TBD` parts on K4 Hatchback 2026 (excluded by X-001).
- After the source file was edited by hand (R-22-Q2): the `DOH14AP100` pair became identical and is removed as a copy (layer 1). The 10 remaining flags are all `TBD` rows. With X-001 applied: **0**.

**Open (R-24-Q1):** what to do in layer 3. Pax M.'s note from the analysis (2026-12-29): *"Since the goal is to make sure that we are not duplicating, we will make this pass as long as the price, labour hours, and description are different… make it a layered sequence of checks."* Two readings:
- (a) Records that differ in price or labour are **different offers** and both pass.
- (b) Records with the **same** price, labour and description are the same offer and one is kept; any difference is a conflict for Kia.

Not seen in the April 2026 file yet, so no record is affected today.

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

An **alias table** maps every name written in the data to one standard name, so the same trim or model written differently (finding C1: `EX Prem` / `EX Premium`, `GTL` / `GT-Line`, `Pkg` / `Pack`) is treated as one. It applies to trim names, model names and any other name used for matching. The source value is kept; the standard name is added next to it (G-06). *For Kia, the model aliases are applied to the data itself as a cleaning step: see R-28.*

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

### R-25 One trim cell holds one trim; `+` is part of the name (all OEMs) — Confirmed 2026-12-29

Each trim column holds **one trim**. A trim text can carry configuration detail with it (transmission, drivetrain, package), which is read into separate standard values by the trim reading (R-16, R-17; design section 6). It is never split into several trims.

- **`+` is part of a trim name, not a separator.** Validated by Pax M. on the April 2026 file. Every value the notebook flagged as `possible_multiple_trims_in_cell` is a single trim: `LX+`, `EX+`, `SX+`, `Premium +`, `Wind +`, `LX+ MT`, `LX+ IVT` (`MT` / `IVT` are the transmission).
- `Premium +` and `Wind +` are spelled with a space; the alias table maps them to the standard names (R-16).
- A cell is suspected of holding several trims only when it contains `,`, `;`, `/` or the word `and`. These would be reported for review, not split automatically. None in the April 2026 file.

*To update:* the notebook's `expand_trims` still flags `+` (1,105 trim rows in 2025+, all false alarms). It should flag only the separators above.

### R-28 Vehicle names are standardized while cleaning, from the config, keyword by keyword (all OEMs) — Confirmed 2026-12-29

**Rule (Pax M., 2026-12-29):** abbreviations and spelling variants in vehicle names are replaced by the standard name **during data cleaning**, on **both datasets**, so the same vehicle is written the same way everywhere:

| Dataset | Columns | When |
|---|---|---|
| Accessory file | `model` and every trim column | Right after reading and renaming columns, before the duplicate check (R-11) |
| Vehicle catalogue | `Description` | Right after the catalogue duplicates are removed (R-18), before matching |

**Config driven, by keyword.** The replacements live in `config/models.yaml` → `aliases`. Each entry is a **keyword** (a word or phrase), **never a whole description**. One entry fixes every line that uses the word:

| Entry | Example (catalogue 2026) |
|---|---|
| `Plug-in Hybrid: PHEV` | `Sportage Plug-In Hybrid EX Premium AWD` → `Sportage PHEV EX Premium AWD` |
| `Hybrid: HEV` | `Sportage Hybrid EX Premium AWD` → `Sportage HEV EX Premium AWD` |
| `Sortento: Sorento` | `Sortento HEV LX AWD` → `Sorento HEV LX AWD` (2027) |
| `HB: Hatchback` | `K4 (HB) EX IVT` → `K4 (Hatchback) EX IVT` |
| `Niro HEV: Niro` | accessory model `Niro HEV` → `Niro` (plain Niro is the hybrid) |

How it's applied:
1. Whole words only, case ignored, in the order of the config ("Plug-in Hybrid" must stay above "Hybrid").
2. A standard name written twice is kept once: `Sorento Plug-in Hybrid EX PHEV AWD` → `Sorento PHEV EX PHEV AWD` → `Sorento PHEV EX AWD`.
3. Nothing else changes: case, spacing and punctuation stay as they come (R-14).
4. The original value is kept next to the new one in one column, `standardized_from` (e.g. `model: Niro HEV`), so each row shows what it was (G-06). It is a single column so that no new `trim_…` column appears for the trim expansion to read as a trim.
5. Every change is logged: source row, column, original, standardized, rules applied (G-02).
6. The duplicate check compares the standardized values and ignores `standardized_from`, so two records that differ only in spelling are removed as copies.
7. A new abbreviation is added to `models.yaml`, not to the code.

The trim readings (`EX Prem` → `EX Premium`, `GTL` → `GT-Line`, interiors, packages) stay in `keywords.yaml`. They are applied when a description is read into categories for matching (R-26), and the text isn't rewritten.

**April 2026 files:** 77 accessory rows (`Niro HEV` → `Niro`), 73 catalogue lines (all years; e.g. 8 Sportage Hybrid / Plug-In Hybrid lines for 2026, 16 K4 hatchback lines). The matching result doesn't change (it already read these names through the config): the 3 Sportage HEV / PHEV `EX Premium` lines get no parts **because the accessory file lists only `EX` and `SX` for every Sportage HEV and PHEV year**, not because of the abbreviation (R-21, R-26-Q1).

*Prototype:* `standardize_vehicle_names` in the analysis notebook, 2026-12-29, tested on pandas 2.2.2 and 3.0.5.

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

**At most two model numbers per SKU (Pax M., 2026-12-29).** Kia may switch a vehicle to a new model number and keep the old one, so **one or two numbers on a line (same description and year) are valid and not flagged**, whether the two look alike (`HSB8J9A1JGG0NY` / `HSB8J9A1JBS0GG0NY`) or not (`HSB8J9A1JHH380` / `HSB8J9A1JBS0HH408`). **More than two is a DQ error.** The numbers are still attached (no part is lost), but the line is reported to Kia. In 2025–2026 that's 6 Sportage lines, all with 3 numbers: X-Line AWD and X-Line Limited (both interiors), 2025 and 2026.

**Confirmed 2026-12-29 (Pax M.):** these 6 lines are legitimate. Their numbers are **different styles of the same trim**; the catalogue extract has no style column (`Style_ID`) yet, so they look like one line with three numbers. All their numbers are attached. The check stays in the QA report (as a warning, with this note) until the style column is added; the limit of 2 is then expected to apply per style. *Not decided yet: whether the rule becomes "at most 2 numbers per style" once `Style_ID` is available.*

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

### R-26 An accessory vehicle maps to many catalogue lines, through model + trim (all OEMs) — Reviewed 2026-12-29

**The relationship is one-to-many** (Pax M., 2026-12-29). The accessory file names a **model** (`Carnival HEV`) in one column and its trims in the trim columns. The catalogue has no separate model column: model and trim are both inside `Description` (`Carnival HEV EX`, `Carnival HEV LX+`, `Carnival HEV SX+`). So one accessory model covers several catalogue lines, and one accessory (model, year, trim) can cover several lines too:

| One accessory trim covers several lines when… | Example | Handling |
|---|---|---|
| The catalogue splits by interior or exterior colour | Sportage 2025 `EX Premium` → `EX Premium AWD (Black Int.)` and `(Red Int.)` | All attached; colour is never matched (001-D5) |
| The accessory names no drivetrain | Seltos 2025 `EX` → `EX FWD` and `EX AWD` | All attached; drivetrain only checked when named (001-D5) |
| A line has two model numbers (old and new) | `Carnival EX` 2025 → `HSB8J9A1JGG0NY` and `HSB8J9A1JBS0GG0NY` | All attached (R-18, 001-D2); more than two is an error |

**Matching is done on model + year + trim, never on the model alone.** A model-only search on `Description` is not reliable:
- A plain name found inside a longer one picks up the wrong model: `Sportage` would also find every `Sportage HEV …` and `Sportage PHEV …` line, and `K4` every `K4 (HB) …` line. The catalogue description must be split into model, submodel and trim first (R-19), then compared part by part.
- Names must be read through the config before comparing: `PE` is dropped (`Carnival PE` = `Carnival`). **`PE` = Product Enhancement**, Kia's name for a mid-cycle update (facelift), **not "Premium"**: Kia's own press material names the 2024 update "Kia Sorento PE" (press.kia.com, `5523 Kia Sorento PE.pdf`), and trade press describes PE as Kia's mid-life facelift. The model year already identifies the version, so `PE` is never used for matching (`categories.yaml`: `generation`). Checked 2026-12-29 at Pax M.'s request; a Kia Canada confirmation would still be welcome. Also: `Niro HEV` = plain `Niro`, `Hybrid` = `HEV`, `Plug-in Hybrid` = `PHEV`, `Sortento` = `Sorento`, `(HB)`/`HB` = `Hatchback` (`models.yaml`), and the accessory trim readings (`GTL`, `EX Prem`, `Wind +`, `SX Turbo`, `Pkg`/`Pack`/`Package`, EV9 2025 `GT`) come from `keywords.yaml` and the vehicle files.
- The catalogue's full-file copy must be removed first (R-18). Otherwise every line counts twice.

**Review of the April 2026 files, years 2025–2026** (prototype in the analysis session, same readings as the config):

| | Count |
|---|---|
| Accessory (model, year, trim) values | 153 (plus 6 trim rows with no trim: R-08) |
| Matched to at least one catalogue line | **137** (9,267 of 10,294 trim rows) |
| Matched to exactly one catalogue line | 112 (one line can still carry two model numbers) |
| Not matched | **16** (1,027 trim rows) |
| Catalogue lines 2025–2026 reached by an accessory | 263 of 266 |

**All 16 unmatched values are confirmed cases: the accessory file lists vehicles that were not sold.** Nothing on our side can or should match them. They are reported to Kia (R-07, R-21):

| Accessory value | Records | Why | Confirmed |
|---|---|---|---|
| Telluride 2026 (EX, SX, SX Limited, X-Line, X-Pro) | 403 | No 2026 model year in Canada | Pax M. 2026-12-22 (`telluride.yaml` N1) |
| EV6 PE 2026 (6 trims) | 256 | EV6 not sold in Canada for 2026 | Pax M. 2026-12-22 (`ev6.yaml` N2) |
| Sorento PHEV PE 2025 LX | 85 | 2025 PHEV sold as EX and SX only | Pax M. 2026-12-22 (`sorento.yaml` N2) |
| Sorento HEV PE 2025 LX | 83 | 2025 HEV sold as EX and SX only | same |
| Carnival HEV 2025 SX | 80 | 2025 hybrid sold as LX+, EX, SX+ | Pax M. 2026-12-22 (`carnival.yaml` N1) |
| Sportage PHEV 2025 EX | 78 | 2025 PHEV sold as EX Premium and SX | Pax M. 2026-12-22 (`sportage.yaml` N3) |
| K4 2025 EX Prem | 42 | No 2025 K4 EX Premium | Pax M. 2026-12-22 (`k4.yaml` N1) |

**The other direction (information, R-21):** 3 catalogue lines get no parts, all hybrid `EX Premium`: Sportage HEV 2026 (`JWWDD5G1GEV1GG750`), Sportage PHEV 2025 (`JWWDD5G1GEV2GG612`) and 2026 (`JWWDD5G1GEV2GG752`). **Question for Kia (R-26-Q1):** Sportage PHEV 2025 is the clearest case. The accessory file lists `EX` and `SX`, the catalogue `EX Premium` and `SX`. Is the accessory file's 2025 PHEV `EX` meant to be the `EX Premium`? If yes, it becomes an `accessory_readings` entry in `sportage.yaml` and 78 records gain a vehicle. Until then the two are not linked: a trim is never guessed.

**Model numbers: the check (R-18 rule, R-26-Q2 for Kia).** Each catalogue line (description + year) may have **one or two** model numbers: Kia may keep a vehicle's old number next to its new one (Pax M., 2026-12-29). Two numbers are accepted whether they look alike or not. The catalogue has two formats: 14 characters (`HSB8J9A1JGG0NY`) and 17 (`HSB8J9A1JBS0GG0NY`, often the same number with `BS0` added after the 9th character). Some valid pairs differ more: `Carnival SX` 2025 `HSB8J9A1JHH380` / `HSB8J9A1JBS0HH408`, `K4 GT-Line Turbo Limited` 2025, `Soul EX`, `EX+` and `EX Premium` 2025, `EV4 Light`, `Wind` and `Wind Premium FWD` 2026, and every Seltos 2027 line. **None of these is flagged.**

What is flagged:

| Check | Level | 2025–2026 lines | Examples |
|---|---|---|---|
| More than 2 model numbers on a line | **Error** | 6 | `Sportage X-Line AWD` 2025 (`GYWDL9A1KDD595`, `GYWDL9A1KDD650`, `GYWDL9A1KBS0DD650`); `X-Line Limited` (both interiors) 2025; the same 3 lines for 2026. *Confirmed legitimate 2026-12-29: different styles of one trim (R-18); attached, reported as a warning until `Style_ID` is in the extract* |
| A number that isn't 14 or 17 characters | To check | 1 | `Niro EV Wind` 2026 `TOW5ZHZBS0DD1MO` (15 characters, `7Z` missing next to `TOW5ZHZ7ZBS0DD1MO`): looks like a typo |
| A number on more than one line or year | Error (R-18) | 0 | — |

The 2027 lines (no accessories yet) add 7 numbers of unusual length: `PV5 Plus Van` `7WFAZFZ7ZBS0L006` (16 characters), and six Sportage lines with a 6-character code (`SP751V` to `SP756V`) next to their 17-character number.

All numbers stay attached (001-D2), so no part is lost; the flagged lines go to Kia. To ask: which number is current on the six Sportage lines with three, and is `TOW5ZHZBS0DD1MO` an error? In the notebook, `match_vehicle_skus` reports these in the audit's `number_check` column; the limit is `MAX_MODEL_NUMBERS = 2`.

**In the analysis notebook (2026-12-29):** `match_vehicle_skus(vehicle_parts_df, catalogue)` replaces `match_model_years`. It reads `config/` (models, aliases, keywords, `match_rule`, `accessory_readings`), so the notebook and the pipeline use the same readings. A text with a word the config doesn't know is reported as `not read` and never matched. It returns the audit (every accessory value and every catalogue line no accessory reached, each with a reason, plus the model-number check) and `sku_map` (accessory row × model number). The catalogue is deduplicated and cut to the year window first. Tested on pandas 2.2.2 and 3.0.5. On the April files it gives the same result as an independent prototype for all 153 values, and no accessory reaches another model's line.

### R-27 A combined model name means every model it names: `Rio/Rio5` (all OEMs) — Noted 2026-12-29, to build later

**Assumption (Pax M., 2026-12-29):** `Rio` and `Rio5` are two different models. An accessory record whose model is `Rio/Rio5` applies to **both**: the part fits the Rio (sedan) and the Rio5 (hatchback).

The data agrees:
- **Accessory file:** 48 records name `Rio/Rio5`, model years 2018–2021 (1), 2018–2022 (4) and 2018–2023 (43). No record names `Rio` or `Rio5` alone.
- **Catalogue:** the sedan is `Rio …` (2019–2022). The hatchback is `Rio 5-door …` up to 2022 and `Rio5 …` in 2023, the only Rio model in 2023 (no sedan that year).

**What the full solution must do:**
1. Split a combined name on `/` into its models (`Rio/Rio5` → `Rio` + `Rio5`). The record is then matched against each model separately, and a trim or year missing for one model is reported for that model only.
2. Treat `Rio 5-door` and `Rio5` as the same model (an alias in `models.yaml`).
3. Never treat the `/` as one combined name: today the matching normalizes `Rio / Rio5` to the single name `rio/rio5`, which matches nothing.
4. Apply this to any OEM whose file combines models this way.

**Not a priority today.** Rio's last model year is 2023, outside the 2025+ window (R-23), and `Rio/Rio5` is one of the 5 older names that aren't in the config yet (design, step 9). It is recorded here so it isn't lost when older years or a full history are processed.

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

**April 2026 (file as received):** C-001 changes 1 value (row 2147). X-001 excludes 5 records.

**Open (R-22-Q1):** row 2148, `DOF14AC200RBQ`, is the mirror case: English `COMPLETE ASSY-CARPET MATS (6P)`, French `TAPIS DE PLANCHER (7P)`. Rows 2147 and 2148 sit next to each other, and their French descriptions look **swapped**. A second correction, C-002 (`(7P)` → `(6P)` on `DOF14AC200RBQ`), is drafted in `corrections.yaml` but commented out until confirmed.

**Related check:** a passenger count that differs between the English and French descriptions of a record (`6P` vs `7P`) is a DQ issue. It found these two records. Once a record is corrected, its issue becomes information ("corrected by C-001").

**Open (R-22-Q2): the April 2026 file was edited by hand.** During the analysis, two cells of the working copy (`datasets/KIA 202604 Accessories Application Chart.xlsx`) were corrected directly. Pax M.'s note: "I had to correct the data from the source file to make sure the values are consistent".

| Excel row | Part | Column | As received | Now |
|---|---|---|---|---|
| 2147 | `DOH14AP100` (EV9 2024–2026) | Accessory Description (EN) | `COMPLETE ASSY-CARPET MATS (7P)` | `CARPET MATS (7P)` |
| 2147 | `DOH14AP100` | Accessory Description (FR) | `TAPIS DE PLANCHER (6P)` | `TAPIS DE PLANCHER (7P)` |

Effect: row 2147 is now identical to row 2150. It is removed as a copy (R-11, layer 1 of R-24), and C-001 finds nothing to change (`ACCESS_CORR_NO_MATCH`).

This goes against three confirmed rules:
- source values are not edited (R-20, R-22);
- a description with a value is never changed (R-12);
- every change is logged with its old value (G-02). A hand edit leaves no log, and next month's file from Kia will have the same error again.

To decide:
- (a) restore the file as received, and let C-001 fix the French with a log entry (R-11 then keeps both descriptions as a variation); or
- (b) keep hand edits to working copies as an accepted practice, recorded in this document each time.

The edit is not committed; the committed file is still as received.

---

### R-29 Accessories with their model numbers: the output view and its QA report (all OEMs) — Confirmed 2026-12-29

**What it is (Pax M., 2026-12-29):** one table that attaches the catalogue model numbers to the accessory rows and keeps every accessory column, so the data can be read in full. Checked with a vehicle list for Sportage PHEV 2026: the accessory file's `Sportage PHEV PE` is the catalogue's Sportage PHEV, whose 2026 lines are `EX AWD` (`JWWDD5G1GEV2GG751`), `EX Premium AWD` (`…GG752`), `SX AWD w/Black Interior` (`…HH898`) and `SX AWD w/Red Interior` (`…HH899`). The accessory file lists `EX` and `SX`, so its parts go to `…GG751`, `…HH898` and `…HH899`; `EX Premium` gets none. **The same structure applies to every model.**

**Rules:**
1. **One row per accessory row × model number.** A matched accessory row (R-26) gets every model number of every catalogue line it matches: interiors, drivetrains, styles, old and new numbers.
2. **Every model number is attached**, including lines with more than 2 numbers (styles, R-18) and numbers of unusual length. Those are reported in the QA, not dropped.
3. **Left out of the view, listed with the reason** in a separate table (`not_attached`), one row per accessory row; a row can have several reasons:
   - no catalogue match (the R-26 reason, e.g. `year not in catalogue`);
   - placeholder part number `TBD` (X-001, R-09);
   - no trim (orphaned record, R-08);
   - missing labour hours (R-04; until the labour backfill, 001-D3b, runs in the notebook);
   - missing French description (B3).
4. **Two trims of one record that read as the same vehicle give one row** per part + model number. The first trim (by trim column) is kept, and the other is named in `also_listed_as`. Example: EV9 2025 `GT` and `Land AWD GT-Line Pack` (both = Land w/GT-Line Pkg, `ev9.yaml`), 57 parts.
5. **The same part on the same model number from two different records is kept** and reported (R-24, R-24-Q1).

**QA report** (one row per check, status PASS / WARN / FAIL / INFO):

| Check | Fails / warns when |
|---|---|
| Reconciliation | accessory rows in ≠ attached + not attached |
| Not attached, by reason | (information: counts and parts per reason) |
| Every attached row reached the view | a kept row is missing from the view (and isn't named in `also_listed_as`) |
| Model number and catalogue line on every row | any is blank |
| No repeated part + model number within a record | any repeat |
| Catalogue year = accessory year | any differs |
| Each accessory model only reaches its own catalogue model | e.g. a Sportage part on a Sportage HEV line |
| Each model number belongs to one catalogue line | a number on two lines |
| Same part + model number from different records | R-24 (warning) |
| Lines with more than 2 model numbers / numbers of unusual length | (warning, attached) |
| No blank part number, descriptions (EN/FR), MSRP, dealer cost, labour hours | any blank (warning) |
| Rows carrying a DQ tag, totals, coverage | (information) |

**April 2026 files, 2025–2026:**

| | |
|---|---|
| Accessory trim rows in | 10,300 |
| Attached | 7,995 rows → **15,608 view rows**, 350 parts, 263 model numbers (of 266) |
| Not attached | 2,305 rows: missing labour hours 1,255; year not in catalogue 659; trim not in catalogue 368; `TBD` 14; missing French 5; no trim 4 (first reason per row) |
| EV9 trims merged | 110 rows |
| QA | 14 pass, 2 warnings (the 6 Sportage style lines; `TOW5ZHZBS0DD1MO`), 0 fail |

*Prototype:* `attach_model_numbers` in the analysis notebook (`accessory_skus_df`, `not_attached_df`, `qa_report`), 2026-12-29, tested on pandas 2.2.2 and 3.0.5.

### R-30 Export: one file with the data sheets, the review and the requests to the source (all OEMs) — Confirmed 2026-12-30

**What it is (Pax M., 2026-12-30):** one Excel file per run, `output/kia_accessories_<YYYYMMDD_HHMMSS>.xlsx` (git-ignored), holding the data sheets (VW layout) and the report sheets, with descriptive sheet names. Design and sheet list: [planning/ideas/002_kia_export_and_reports.md](planning/ideas/002_kia_export_and_reports.md).

**Rules:**
1. **Data sheets:** one sheet per vehicle (model + submodel), **all its years**; the VW columns plus `DescriptionFR` and `CommentsFR` (001-D7); part and model numbers written as text; sorted by part, year, model number.
2. **`Variant`** is the catalogue line read through the config: trim, package (`<name> Pkg`), appearance package, seating, transmission, drivetrain, body style, **interior and exterior colour** (so the interior lines of one trim are told apart: `X-Line Limited Black`).
3. **Causes, not rows:** every issue is reported once per cause (per part, per vehicle and year or trim, per record), with an id, a severity, who acts (`us` / `Kia`) and the affected rows on a detail sheet.
4. **Each row that isn't exported is counted under exactly one cause,** its first blocking reason: placeholder part number → no trim → not in the catalogue → missing labour hours → missing French description. Nothing is asked of Kia about a vehicle that isn't sold, beyond confirming it isn't sold.
5. **Requests to Kia** use Kia's own keys: part number, Excel row, model and trim as written in their file. Fill-in columns are shaded and last, with drop-downs for choices. Missing labour hours: **one request per part** (with the models and trims it fits and the hours known elsewhere in the file), and a **pre-filled sheet by model and trim** for when the hours differ.
6. **Checks written with the file:** data rows = view rows; rows not exported = rows counted under causes; the row flow adds up; every request id is a cause; coverage zeros = trims with no accessories.

**April 2026 files, 2025–2026:** 19 data sheets, 15,608 data rows; 50 causes (18 missing labour, 7 vehicles not sold, 4 without trims, 5 `TBD`, 3 trims with no accessories, 2 repeated trims, 1 French, 1 reversed range, 7 catalogue number warnings, 1 merge, 1 copy removed); 10 request sheets for Kia; QA 0 fail, 2 warnings.

*Prototype:* `export_accessories_report` in the analysis notebook, 2026-12-30, tested on pandas 2.2.2 and 3.0.5 (identical workbooks).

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
| 2 | Clean column names; keep text values as they come; standardize vehicle names from the config aliases (model and trim columns); then apply the corrections and exclusions | G-06, R-14, R-28, R-22 |
| 3 | Remove repeated records; tag records that differ only in description | R-11 |
| 4 | Flag TBD comment records as warnings (placeholder part numbers are already excluded in step 2); check column completeness | R-09, R-15 |
| 5 | Validate the part number (enforced rules only), then the descriptions (EN and FR present), then the model (availability), then the years and numbers | G-05, R-01, R-05, R-07 |
| 6 | Correct the reversed year ranges | R-06 |
| 7 | Fill blank essential values from matching records; anything left blank is incomplete | R-02, R-03, R-04 |
| 8 | Handle blank trims (orphaned records or all trims) | R-08 |
| 9 | Expand by year, keep only the years in the window, remove repeats, then check each year is offered for the model | R-23, R-11, R-07 |
| 10 | Remove repeated trims within each record (logged and reported), apply the trim and model aliases, expand by trim (one trim per cell, `+` kept), remove repeats, then check that each fitment comes from one record | R-10, R-16, R-17, R-25, R-11, R-24 |
| 11 | Load the catalogue: remove duplicates, standardize `Description` with the same aliases, split it into model and trim (model fetch module); check model numbers (at most 2 per line) | R-18, R-28, R-19, R-20 |
| 12 | Match accessories to catalogue vehicles on model + year + trim (one accessory trim → one or more catalogue lines); attach the model numbers (view + not-attached list + QA report); write the coverage report in both directions | R-21, R-26, R-27, R-29 |
| 13 | Write the clean output, the DQ issues, the warnings, the alarms and the change log: one file with the data sheets (one per vehicle), the run summary, the review by cause and the requests to Kia | G-01, G-02, R-30 |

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
| R-22-Q1 | `DOF14AC200RBQ` (row 2148): is it the 6-passenger mat? If yes, enable C-002 |
| R-22-Q2 | The April file was edited by hand (row 2147): restore it and let C-001 correct it, or accept hand edits? |
| R-24-Q1 | Two records give the same fitment but differ in price, dealer cost or labour: keep both, or report as a conflict? |
| A10 (R-10) | For Kia: rows 872 and 949 list `X-Line Limited` twice. Is another trim missing from these records? |
| R-26-Q1 | For Kia: is the accessory file's Sportage PHEV 2025 `EX` the catalogue's `EX Premium`? (78 records; the 3 hybrid `EX Premium` lines get no parts today) |
| R-26-Q2 | For Kia: is `TOW5ZHZBS0DD1MO` (Niro EV Wind 2026, 15 characters, next to `TOW5ZHZ7ZBS0DD1MO`) a typo? It is attached for now (Pax M. 2026-12-29). *(The 6 Sportage lines with 3 numbers are answered: different styles, R-18.)* |
| R-18-Q1 | Once the catalogue extract has `Style_ID`: does the model-number limit become "at most 2 per style"? |
| R-27 | Build later: split `Rio/Rio5` into both models; alias `Rio 5-door` = `Rio5` |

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
| 2026-12-29 | A10, R-10 | Repeated trim in a record: still removed (one row per part, vehicle, year and trim), but the kept row is tagged `duplicate_trim_in_row` and the record is reported as a warning, because the repeat may hide a missing trim (Pax M.). |
| 2026-12-29 | R-23 | Year window filter: a record is kept if its range reaches the window; backwards ranges judged the right way round; unreadable years kept for R-06; expanded years trimmed to the window. Same day (Pax M.): the filter runs **after the year expansion**, on one year per row, never at load time; the notebook calls `filter_by_year` on `yearly_df` (2025+); the pipeline tags in stage 1 and filters after the backfill (001-D3b). |
| 2026-12-29 | G-08 | Rows are never renumbered; every row keeps its source row to the output. The notebook's `remove_duplicates` no longer resets the index. |
| 2026-12-29 | R-24 | Same fitment from two records: checked after the trim expansion, in layers (identical → copy removed; description only → variation; price/labour differ → open R-24-Q1). |
| 2026-12-29 | R-25 | Validated (Pax M.): trims with `+` (`LX+`, `EX+`, `SX+`, `Premium +`, `Wind +`, `LX+ MT`, `LX+ IVT`) are single trims; extra detail (transmission) is read into standard values, never split. |
| 2026-12-29 | A4, R-08 | Validated (Pax M.): records with no trims are missing applicability; set aside and sent to Kia to advise. `TBD` records are ignored but listed in the output as excluded. |
| 2026-12-29 | R-22-Q2 | Found: the April file's row 2147 (`DOH14AP100`) was edited by hand (EN and FR description). Recorded as open; conflicts with R-12 and R-22. |
| 2026-12-29 | R-26 | Stated by Pax M.: accessory → catalogue is one-to-many; the accessory model is inside the catalogue `Description` with the trim (`Carnival HEV` → `Carnival HEV EX`, `LX+`, `SX+`). Matching is on model + year + trim after the config readings. Review 2025–2026: 137 of 153 accessory trims matched; the 16 unmatched are all confirmed vehicles that weren't sold. Open for Kia: R-26-Q1 (Sportage PHEV 2025 `EX`), R-26-Q2 (model numbers that don't pair up, one 15-character number). |
| 2026-12-29 | R-26, F4 | Notebook matching replaced (Pax M.: "improve the matching logic to increase accuracy and trust"): `match_vehicle_skus` matches on model + year + trim with the config's readings and `match_rule`; the partial name search is gone. The catalogue is deduplicated (the notebook's earlier call didn't keep the result) and cut to the year window. |
| 2026-12-29 | R-18, R-26 | Model numbers (Pax M.): up to **2 per SKU** are valid (Kia may keep the old number next to the new one), whether or not they look alike, and aren't flagged. More than 2 is a DQ error (6 Sportage X-Line lines in 2025–2026). Numbers of unusual length stay flagged to check. |
| 2026-12-29 | R-28 | Vehicle names standardized during cleaning, on both datasets (accessory model + trims, catalogue `Description`), from `models.yaml` aliases defined **by keyword, not whole description** (e.g. `Hybrid` → `HEV`, `Plug-in Hybrid` → `PHEV`). Originals kept in `standardized_from`, every change logged; the duplicate check ignores the original. |
| 2026-12-29 | PE | Checked at Pax M.'s request: `PE` = Product Enhancement (Kia's mid-cycle update / facelift), not Premium (Kia press: "Kia Sorento PE"). No change: `PE` is already a `generation` value, never matched. |
| 2026-12-29 | R-26, R-29 | Confirmed by Pax M. with a vehicle list: `Sportage PHEV PE` = catalogue Sportage PHEV; 2026 has EX, EX Premium, SX (2 interiors). Matching records go to every matching model number; the ones that don't match are left out. The same structure applies to every model. |
| 2026-12-29 | R-29 | Output view decided (Pax M.): EV9 trims that read as the same vehicle → one row per part + model number; **all model numbers attached** (the 6 Sportage lines with 3 numbers are different styles of one trim, `Style_ID` to be added to the extract); rows missing labour hours or French description → not attached, listed with the reason. `TBD` part numbers excluded (X-001). |
| 2026-12-29 | R-27 | Assumption (Pax M.): `Rio` and `Rio5` are two models; a `Rio/Rio5` record applies to both. Documented for the full solution; not a priority (last year 2023). |
| 2026-12-30 | R-30 | Export decided (Pax M.): **one file** with the data sheets and the report sheets, descriptive sheet names; data sheets one per vehicle with all its years (VW layout + French); `Variant` = VW style + interior / colour (option c); missing labour requested per part, with a pre-filled by-trim sheet. Built as notebook functions (plan 002). |
