# 04 — Accessory Semantics

**Status:** Draft, for review
**Updated:** 2026-12-24
**Links:** [glossary](01_GLOSSARY.md#accessories-acc) · [ontology](02_ONTOLOGY.md) · [OEM crosswalk](05_OEM_CROSSWALK.md) · [data dictionary](06_DATA_DICTIONARY.md#4-silveraccessory_fitment)
**Summary:** What an accessory record says, how its text, prices and status are defined, the five ways OEMs state fitment, and how all of them end in one canonical grain.

## 1. What one accessory record says

Every OEM row, whatever its layout, makes the same kinds of statement:

| Statement | Concepts | Example (Hyundai, 2026-02 file) |
|---|---|---|
| **What it is** | part number, name, description, category, group | `S8H12AP000`, Premium Folding Cargo Tray, Interior / Cargo Compartment |
| **What it fits** | fitment statement: model, years, trims | Palisade, 2024–2024, Pref / Urban / Calli |
| **What it costs** | MSRP, dealer net, labour hours | 302.70, 207.11, 0 h |
| **What to know** | comments | — |
| **Where it is in its life** | part status | Outgoing Part Flag = Y (row 4) |

The canonical model keeps these five groups apart. Each has its own rules.

## 2. Identity

- An accessory is identified by **(`oem`, `part_number`)** ([ONT-04](02_ONTOLOGY.md#4-invariants-always-true)).
- The same part number appears on many rows: one per model, year range or trim set. The Kia R-02 fill rule relies on this ("fill a blank value from the same part elsewhere in the file").
- A part number is **never changed**: no padding, trimming, case change or reformatting. A part number that breaks a format rule is reported, not fixed (BR-PN-01..03).
- VW supplies the number in two spellings (`Material` `5GM-071-496-  -8Z8`, `Part #` `5GM071496  8Z8`). Which one is the canonical part number is set in the VW config, and the other is kept in bronze.

## 3. Text

| Concept | Required | Meaning | Rule |
|---|---|---|---|
| `accessory_name_en` / `_fr` | yes | Short label shown as the product name | Never corrected (Kia R-12). French required wherever English is |
| `marketing_description_en` / `_fr` | no | Longer selling text (Mazda, Honda 2026 only) | Never corrected |
| `comment_en` / `_fr` | no | Fit, install or pricing notes | Optional per record. An all-empty comment column raises a flag (Kia R-15) |
| `category_en` / `_fr`, `group_en` / `_fr` | no | OEM's grouping | As given. A common list is To confirm (V3-Q14) |

**A known trap:** most OEMs label the short name "Description" (Hyundai `Accessory Description (EN)`, Mitsubishi `English Description`). Mazda and Honda have both a name and a longer description. v3 calls the short one a *name* everywhere, so the two can't be confused.

## 4. Fitment statements and fitment scope

A fitment statement says *this accessory fits these vehicles*. Statements differ in two ways: the **layout** they arrive in, and the **relationship** between the part and the vehicles they state.

### 4.1 Layouts

| Layout | OEMs | What a source row says | How it becomes canonical rows |
|---|---|---|---|
| Trim slots + year span | Hyundai / Genesis, Kia | model, `From`–`To` years, up to 8 trim names | `expand_year_span` × `unpivot_columns` (one row per year × trim slot) |
| Trim matrix, one sheet per model-year | Mitsubishi, Honda 2026 | part; model and year from the sheet; a marker per trim column | `extract_context` + `unpivot_marker_matrix` (one row per marked trim) |
| One sheet per trim | Honda 2025 | part on the trim named by the sheet | sheet context → trim |
| Model + year | VW | model, year; no trim | one row per model × year (scope `model_year`) |
| SKU given | Mazda | year, carline, model code + package code | one row per SKU; matching skipped, SKU verified |

### 4.2 The part to vehicle relationship

A fitment statement relates a part to vehicles through **constraints**. Each constraint narrows the set of vehicles. A statement with no constraint fits the whole model-year. These are the relationships a part can have:

| Relationship | The part fits | Constraint named | Example | Seen at |
|---|---|---|---|---|
| **All trims** | every vehicle of the model-year | none | VW Golf GTI 2024 | VW; a blank trim read as `all_trims_of_model` |
| **Trim family** | every vehicle of one or more trims, whatever their packages, powertrains or drivetrains | trim | Hyundai Palisade 2024 `Pref`, `Urban`, `Calli` | Hyundai, Genesis, Kia, Mitsubishi, Honda |
| **Series** | every vehicle of a named series of the model | series | a sporty or rugged line sold under its own name (Hyundai `N Line`, Kia `X-Line`) | How it relates to fitment is confirmed per OEM at onboarding |
| **Fuel type** | vehicles with one powertrain: gas, hybrid, plug-in hybrid, electric | powertrain | Hyundai `Calli HEV`; Mitsubishi `Outlander PHEV` sheet | Hyundai, Kia, Mitsubishi |
| **Other attribute** | vehicles with one drivetrain, seating layout, body or engine | drivetrain, seating, body, engine | Kia `Land AWD`; Genesis floor mats "7 passenger" | Kia, Genesis |
| **Package option** | vehicles with one package option | package name or package option code | Hyundai Ioniq 5 `Lux` (Luxury package); Mazda code `AA00` | Hyundai, Kia, Mazda |
| **SKU** | the named vehicle SKUs only | vehicle key | Mazda `KVSB83AA00` | Mazda |

- **Constraints combine.** `Calli HEV` is trim family + fuel type. `Land AWD GT-Line Pkg` is trim + drivetrain + package option.
- **Series are part of the vehicle configuration** ([VEH-18](01_GLOSSARY.md#veh-18-series)): Chrome and the internal DB describe a vehicle's series alongside its trim. How a series relates to fitment differs by OEM. A file may name the series, a trim within it, or neither. Some OEMs file a series name as a trim (Hyundai's DB has `N-Line` as a `TrimName`), others as a package. So for each OEM, onboarding confirms what a series name in its file means ([checklist §3](../planning/08_OEM_ONBOARDING_CHECKLIST.md#3-part-to-vehicle-relationship)).
- **`fitment_scope`** ([FIT-13](01_GLOSSARY.md#fit-13-fitment-scope), [CL-19](08_CODE_LISTS.md#cl-19-fitment_scope)) records the narrowest relationship a statement names, for reporting and checks.

How often each occurs (v2 outputs, [analysis §3](../planning/07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md#3-fitment-scope)):
- 60–87% of part-model-years fit all trims;
- 5–40% fit a trim family;
- 0–8% fit only some vehicles of a trim (paint pens, mats and liners for one seating layout, powertrain-specific parts). All of these are narrowed by something the source states.

### 4.3 When trim values are too general

The catalogue can know more than the file says. A file writes `Preferred`, and the catalogue has 8 Preferred SKUs for the 2024 Ioniq 5, differing in drivetrain, battery and the Luxury package. The statement doesn't say whether the part fits all 8 or only some. Guessing either way is wrong for some parts, so the meaning of a trim with nothing else named is **set per OEM at onboarding** (`general_trim_means`, [CL-22](08_CODE_LISTS.md#cl-22-general_trim_means)):

| Setting | Meaning | Use when |
|---|---|---|
| `trim_family` | The part fits every SKU of the trim | The OEM confirms its files always name the narrower constraint when one applies. Hyundai writes `Lux` when a part is for the Luxury package only |
| `review` | If the trim covers more than one SKU, the statement goes to review until it is narrowed or confirmed | The OEM's trim values are too general to trust |

There is no default. An OEM can't go live until this is set ([onboarding checklist](../planning/08_OEM_ONBOARDING_CHECKLIST.md#3-part-to-vehicle-relationship)).

### 4.4 Resolving a statement to vehicles

The fitment rule (V3-D37):
1. **Read the constraints.** The vocabulary classifies every token in a trim slot as a trim, series, powertrain, other attribute or package option. A token it can't classify sends the statement to review with the token. Nothing is guessed.
2. **Resolve.** The statement fits every vehicle SKU of its make, model and model year that satisfies **every** constraint it names. A constraint it doesn't name doesn't narrow it.
3. **General trim.** If only a trim is named and it covers more than one SKU, apply the OEM's `general_trim_means`.
4. **Outcome.** One or more SKUs: matched. Fitting several SKUs is the normal result, not an ambiguity. No SKU: unmatched, to review with the checks that failed.
5. **Duplicates.** If two statements give the same part × SKU, apply the OEM's `duplicate_fitment` setting (4.5).

Examples:
- `Palisade 2024 Calli` with `trim_family` → every 2024 Palisade Calligraphy SKU, gas and hybrid, all packages.
- `Palisade 2024 Calli HEV` → only the hybrid ones.
- `Ioniq 5 2024 Lux` → the SKUs with the Luxury package.
- Mazda `KVSB83AA00` → that SKU, verified against the catalogue.

### 4.5 The same part on the same SKU from two statements

**Example.** One file has two lines for the same cargo tray on the 2026 Palisade: line 15 `Calligraphy` at $302.70, and line 40 `Calligraphy HEV` at $319.00. Line 15 covers every Calligraphy, hybrids included. So the hybrid SKU gets the part twice, at two prices, and the API can serve only one.

What happens is **set per OEM at onboarding** (`duplicate_fitment`, [CL-23](08_CODE_LISTS.md#cl-23-duplicate_fitment)):

| Setting | Identical rows | Rows that differ |
|---|---|---|
| `merge_identical` | merged into one | that OEM's publish is blocked, and both lines are listed |
| `narrower_wins` | merged into one | the statement with more constraints wins (`Calligraphy HEV` over `Calligraphy`). If both are equally narrow, the publish is blocked |
| `block` | blocked | blocked |

Every merge and every win is logged.

### 4.6 The canonical grain

In silver, one row = **one stated fitment**: part × model × model year × one trim slot or matrix column, as the OEM states it, normalized. The row carries every constraint it names (trim, series, powertrain, other attributes, package option, SKU) and its `fitment_scope`. Uniqueness by part × SKU is checked in gold, after resolution.

## 5. Prices and labour

| Concept | Meaning | Unit | In gold | Notes |
|---|---|---|---|---|
| `msrp` | Suggested retail price, excluding installation | currency (CAD, To confirm) | yes | Kia `Suggested Base Retail Price`, Honda `List Price` = MSRP: To confirm (V3-Q16) |
| `dealer_net` | Dealer's purchase price | currency | yes, `internal` sensitivity | five OEM names; To confirm they're one concept (V3-Q17) |
| `labour_hours` | Suggested installation time | decimal hours | yes | VW `laborTime` = hours × 100 (To confirm, V3-Q18) |
| labour rate | Dealer hourly rate per province | currency / hour | `gold.labour_rate` (Honda) | NULL where not provided |
| installed price | MSRP + hours × rate | — | **no** | the application calculates it |
| residual value | Leasing / finance value | — | no | Mazda, Honda; To confirm (V3-Q19) |

**Values arrive in many formats:** numbers, text with `$` and commas (Honda 2025 `'$ 1,980.00'`), float noise (`0.8999999999999999`). The `parse_number` step converts and rounds them. The value as received stays in bronze.

## 6. Part status

| Code | Meaning | OEM signal |
|---|---|---|
| `in_development` | Not yet available | Kia `TBD` part number or `In development` comment (Kia R-09: a warning, not a DQ issue) |
| `new` | Newly introduced | `New Part SOS` (Hyundai, Kia), `New or Updated Part` (Kia), `NEW` in Honda column A |
| `active` | Normal | default when no signal |
| `outgoing` | Being discontinued | `Outgoing Part Flag` = Y (Hyundai, Kia) |
| `sell_down` | Selling off stock | `Sell Down Flag` (Kia), Kia `Sell Down` / `Liquidation Accessoires` sheets |
| `removed` | Taken off the list | Hyundai `Removed P code` / `Removed NLS code` sheets |

Whether `outgoing`, `sell_down` and `removed` parts reach the application, and how they're shown, is To confirm (V3-Q15).

## 7. Common and OEM-specific

| | Concepts |
|---|---|
| **Common core** (every OEM, required in silver) | part number, accessory name EN + FR, model, model year, fitment (trim or model number), MSRP, labour hours |
| **Common, optional** | dealer net, comments, category, group, part status |
| **OEM extension** (carried if present) | marketing description (Mazda, Honda), bundle code (Hyundai, Kia), model number (Mazda), labour rate (Honda) |
| **Bronze only** | OEM-calculated values, residual value, display order, images / install-sheet links, SiteCore, overlays, sales figures (Kia `MOS`, `Rolling 12`, `Focus List`) |

Per-OEM detail is in [05_OEM_CROSSWALK.md](05_OEM_CROSSWALK.md).

**To confirm:** VW's master sheet shows no MSRP or dealer price in its data columns (05 crosswalk). If VW doesn't provide MSRP, it can't be in the required core for every OEM (V3-Q22).
