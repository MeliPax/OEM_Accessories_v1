# 07 — Business Rules

**Status:** Draft, for review
**Updated:** 2026-12-24
**Links:** [glossary](01_GLOSSARY.md) · [code lists](08_CODE_LISTS.md#cl-14-reason_code) · [Kia rules](../../source_code/KIA/KIA_DATA_RULES.md) · [VW architecture](../../source_code/VW/ARCHITECTURE.md)
**Summary:** One catalogue of the rules v3 applies, generalized from the Kia rules (G-, R-), the VW MVP and the v3 decisions. Each rule has a scope, the layer or step where it runs, a severity and its source. Values the rules use (ranges, patterns, windows) live in config, not here.

Scope: **all** = every OEM; an OEM name = only that OEM, or configured per OEM.

## 1. Principles (apply everywhere)

| ID | Rule | Source |
|---|---|---|
| BR-GEN-01 | **Nothing is dropped silently.** Every source row reaches silver or quarantine with a reason | Kia G-01 |
| BR-GEN-02 | **Every changed value is logged**: source row, column, old value, new value, rule, and the record the new value came from | Kia G-02 |
| BR-GEN-03 | **Limits and choices live in config**, not code: ranges, patterns, allowed values, windows, blank-trim meaning | Kia G-03 |
| BR-GEN-04 | **Original values are kept** next to every corrected, filled or canonical value | Kia G-06, R-16 |
| BR-GEN-05 | **Case is ignored in every comparison** (matching, duplicates, lookups, header names). Values themselves aren't changed | Kia G-07 |
| BR-GEN-06 | **Checks run in order of importance**: identifying columns first (part number), then text, then numbers. A record is reported against the most important column that fails | Kia G-05 |

## 2. Capture and layout

| ID | Rule | Scope | Step | Severity | Source |
|---|---|---|---|---|---|
| BR-CAP-01 | Capture reads the used range only, row by row, up to a size limit per sheet | all | capture | warn at limit | V3-D23 |
| BR-CAP-02 | Formula cells with no saved value are counted and reported | all | capture | warn | V3-D23 |
| BR-CAP-03 | A file with the same `sha256` as a registered file is rejected as a duplicate | all | registry | block (file) | V3 05 §3 |
| BR-CAP-04 | The file's content (model, year) must agree with its upload details | all | registry | block (file) | inventory: `CRV_2027.xlsm` |
| BR-LAY-01 | Values are read by position first; if the position doesn't hold what's expected, a keyword scan of the top rows finds them | all | reader layout | warn on fallback | V3-D08 |
| BR-LAY-02 | A required context value or header row that can't be found stops the sheet | all | reader layout | block (sheet) | V3-D08 |
| BR-LAY-03 | Headers map to canonical columns by precise keywords, then fuzzy match. A missing required column stops the sheet; unmapped headers are listed | all | resolve headers | block / info | V3-D07, accy_v2 `detect_by_keyword` |
| BR-LAY-04 | An ambiguous header name (one that means different concepts at different OEMs, e.g. `Suggested Base Retail Price`) is mapped in OEM config only | all | resolve headers | — | 05 crosswalk §5 |
| BR-LAY-05 | Placeholder texts (`NULL`, `(blank)`, `N/A`, empty) are read as empty, per OEM list | all | reader layout | — | inventory §4 |

## 3. Part numbers

| ID | Rule | Scope | Step | Severity | Source |
|---|---|---|---|---|---|
| BR-PN-01 | Part numbers are read as text, never as numbers | all | capture / conform | — | Kia R-01 |
| BR-PN-02 | Part numbers are checked against the configured pattern (default letters, digits, `-`, `_`), each rule with its own `enforce` flag | all | conform | quarantine | Kia R-01, R-01b |
| BR-PN-03 | **Part numbers are never changed**: no padding, trimming, case change or reformatting, not even as a suggested alternative. A breaking value is reported, not fixed | all | all | — | Kia R-01a; no-padding decision 2026-10-27 |

## 4. Accessory values

| ID | Rule | Scope | Step | Severity | Source |
|---|---|---|---|---|---|
| BR-ACC-01 | A blank essential value may be filled from the same part elsewhere in the same file, under the configured conditions. The fill is logged | all | conform | — | Kia R-02 |
| BR-ACC-02 | Descriptions are never corrected; translation correctness is out of scope | all | — | — | Kia R-12, R-13 |
| BR-ACC-03 | French text is required wherever its English counterpart is | all | validate | quarantine | Kia (2026-12-01) |
| BR-ACC-04 | `TBD` part numbers and in-development records are warnings with `part_status = in_development`, not DQ issues | Kia (configurable) | validate | warn | Kia R-09 |
| BR-ACC-05 | Comments are optional per record. A comment column that's empty for the whole file raises a flag | all | validate | warn | Kia R-15 |
| BR-ACC-06 | A package or kit is one accessory (one SKU) | all | — | — | V3-D12 |
| BR-ACC-07 | OEM-calculated values are not carried to silver | all | resolve headers | — | V3-D10 |

## 5. Value checks

| ID | Rule | Scope | Step | Severity | Source |
|---|---|---|---|---|---|
| BR-VAL-01 | Numeric values must be within the configured range per column (MSRP, dealer net, labour hours) | all | validate | quarantine | Kia R-05 |
| BR-VAL-02 | Rows outside the pipeline's year window are out of scope (not an error) | all | shape | info | VW §8.1, Kia R-06 |
| BR-VAL-03 | Numbers are parsed from text (currency symbols, thousands separators) and rounded to the column's precision | all | conform | — | inventory §4 |
| BR-VAL-04 | Unit conversions are configured per OEM (e.g. VW `laborTime` → hours) and logged | VW (to confirm) | conform | warn | VW `ACCESS_CLEAN_UNIT_CORRECTED` |

## 6. Data quality

| ID | Rule | Scope | Step | Severity | Source |
|---|---|---|---|---|---|
| BR-DQ-01 | Essential columns must have a value (silver contract `nullable: false`) | all | validate | quarantine | Kia G-04 |
| BR-DQ-02 | A record whose essential value can't be filled is incomplete | all | validate | quarantine | Kia R-04 |
| BR-DQ-03 | Bronze rows × explode factor = silver rows + quarantined rows, or the run fails | all | engine | block | V3 05 §5.3 |
| BR-DQ-04 | Repeated records are removed at every key step, and each removal is logged | all | dedupe | info | Kia R-11 |
| BR-DQ-05 | Data drift beyond the configured thresholds against the previous delivery is reported | all | engine | warn | V3 05 §5.4 |

## 7. Fitment

| ID | Rule | Scope | Step | Severity | Source |
|---|---|---|---|---|---|
| BR-FIT-01 | A record with no trim is read per the OEM's `blank_trims_mean`: `data_issue` → orphaned record; `all_trims_of_model` → expanded and tagged | per OEM | shape | quarantine / — | Kia R-08 |
| BR-FIT-02 | A trim repeated within one record is removed before expanding | all | shape | info | Kia R-10 |
| BR-FIT-03 | The model must be known to the vocabulary for the make | all | validate | quarantine | Kia R-07 |
| BR-FIT-04 | A trim written with a package is a valid trim | all | conform | — | Kia R-17 |
| BR-FIT-05 | Trim and model aliases map source spellings to canonical values; source values are kept | all | normalize | — | Kia R-16, R-20 |
| BR-FIT-06 | Matrix markers are read per [CL-09](08_CODE_LISTS.md#cl-09-fitment_marker) | Mitsubishi, Honda | shape | — | V3-D11 |
| BR-FIT-07 | An orphaned record and a missing model number are different failures and are never reported as each other | all | — | — | correction 2026-11-24 |
| BR-FIT-09 | **Deferred (out of scope for now, V3-D43).** Compare each delivery with the OEM's confirmed interpretation baseline. Until then, whatever arrives is processed, and issues in the data go to review | per OEM | — | — | user decision 2026-12-24 |

## 8. Vehicle catalogue

| ID | Rule | Scope | Step | Severity | Source |
|---|---|---|---|---|---|
| BR-VEH-01 | A configuration is identified by its Chrome style ID, or by its internal record ID when Chrome doesn't have it. Exact duplicates in one source are removed (first kept) | all | vehicle run | info (count) | Kia R-18; identity analysis |
| BR-VEH-08 | A vehicle SKU is identified by its vehicle key (make, model year, model number, plus package option code and / or style ID). The components are configured per make ([03 §3](03_VEHICLE_SEMANTICS.md#3-vehicle-identity-per-make)) | per OEM | vehicle run | — | identity analysis 2026-12-24 |
| BR-VEH-02 | After deduplication, a model number with two descriptions in one year is reported | all | vehicle run | warn | Kia R-18 |
| BR-VEH-03 | Every model number of a description gets the description's parts | all | matching | — | Kia R-18 |
| BR-VEH-04 | The vehicle description is decomposed into model, trim and attributes by the vocabulary | all | vehicle run | — | Kia R-19 |
| BR-VEH-05 | Chrome wins when it has the key. Internal-only vehicles are provisional and replaced when Chrome catches up | all | publish | — | V3 01 §4 |
| BR-VEH-06 | `style_id` identifies a configuration. It is part of the vehicle key only where the make's config says so (Mitsubishi) | per make | — | — | identity analysis 2026-12-24 |
| BR-VEH-07 | A Chrome change to a vehicle already in gold (attribute, model number, removal) is applied only after a person approves it in the review queue. New vehicles are added without review | all | publish | review | user decision 2026-12-24 |

## 9. Matching

| ID | Rule | Scope | Step | Severity | Source |
|---|---|---|---|---|---|
| BR-MAT-01 | Matching is a join on canonical values from the same vocabulary version on both sides | all | publish | — | V3-D19 |
| BR-MAT-02 | A key with no configuration is flagged **once per key**, not per part, with every check written out (model known, catalogue has key, catalogue has year, years known, catalogue state) | all | publish | quarantine → review | VW §7.2 (C1–C5) |
| BR-MAT-03 | A statement resolves to every SKU of its make, model and year that satisfies every constraint it names (trim, series, fuel type, other attribute, package option, SKU). Several SKUs is a normal match. A token the vocabulary can't classify sends the statement to review ([04 §4.4](04_ACCESSORY_SEMANTICS.md#44-resolving-a-statement-to-vehicles)) | all | publish | review (unclassified token) | V3-D37 |
| BR-MAT-07 | A statement naming only a trim that covers several SKUs follows the OEM's `general_trim_means`: `trim_family` fits them all, `review` sends it to review | per OEM | publish | review | V3-D40 |
| BR-MAT-08 | Two statements giving the same part on the same SKU follow the OEM's `duplicate_fitment` (`merge_identical`, `narrower_wins`, `block`). Every merge and win is logged | per OEM | publish | block / info | V3-D40 |
| BR-MAT-04 | OEM-supplied model numbers (Mazda) skip attachment and are verified against the catalogue | Mazda | publish | quarantine → review | V3-D13 |
| BR-MAT-05 | Coverage is reported both ways: vehicles with no accessories (information) and accessories with no vehicle (review) | all | publish | info / review | Kia R-21 |
| BR-MAT-06 | A human-verified fact (never offered, no parts expected until a date) lowers a flag's severity and records who and when. It never deletes the flag. An expired fact returns the flag | all | publish | per fact | VW §8.3 |

## 10. Pricing and labour

| ID | Rule | Scope | Step | Severity | Source |
|---|---|---|---|---|---|
| BR-PRC-01 | Labour rates are extracted only if the OEM provides them; otherwise NULL, never zero | Honda (any OEM) | labour_rate run | — | V3-D16 |
| BR-PRC-02 | Files in one delivery carrying different rate tables are reported | Honda | labour_rate run | warn | inventory §3 |
| BR-PRC-03 | `gold.labour_rate` is append-only: each publish appends a batch, and the valid batch holds the current rates | all | publish | — | V3-D16, V3-D33 |
| BR-PRC-04 | No installed price is calculated | all | — | — | V3-D17 |
| BR-PRC-05 | Hyundai and Mitsubishi labour-rate input cells are not extracted | Hyundai, Mitsubishi | — | — | V3-D18 |

## 11. Where the earlier rules went

| Earlier rule | v3 rule |
|---|---|
| Kia G-01 … G-07 | BR-GEN-01 … 06, BR-DQ-01 |
| Kia R-01, R-01a, R-01b | BR-PN-01 … 03 |
| Kia R-02 … R-06 | BR-ACC-01, BR-DQ-02, BR-VAL-01, BR-VAL-02 |
| Kia R-07 … R-10 | BR-FIT-03, BR-FIT-01, BR-ACC-04, BR-FIT-02 |
| Kia R-11 | BR-DQ-04 |
| Kia R-12 … R-15 | BR-ACC-02, BR-ACC-05 |
| Kia R-16, R-17 | BR-FIT-05, BR-FIT-04 |
| Kia R-18 … R-21 | BR-VEH-01 … 04, BR-VEH-06, BR-MAT-05 |
| VW lookup checks C1–C5, flag log | BR-MAT-02 |
| VW human-verified facts | BR-MAT-06 |
| VW year windows | BR-VAL-02 |
| accy_v2 `orphaned_record_rule` | BR-FIT-01, BR-FIT-07 |
| accy_v2 `model_number_lookup_rule` | BR-MAT-02 |
| accy_v2 `non_null_threshold` (sheet FATAL) | BR-DQ-01 with severity per OEM; a sheet-level block is expressed as a `block` threshold rule |
