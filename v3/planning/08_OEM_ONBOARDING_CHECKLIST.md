# 08 — OEM Onboarding Checklist (requirement gathering)

**Status:** Draft, for review
**Updated:** 2026-12-24
**Links:** [accessory semantics §4](../semantics/04_ACCESSORY_SEMANTICS.md#4-fitment-statements-and-fitment-scope) · [vehicle semantics §3](../semantics/03_VEHICLE_SEMANTICS.md#3-vehicle-identity-per-make) · [code lists](../semantics/08_CODE_LISTS.md) · [identity and fitment analysis](07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md)
**Summary:** The questions to answer with an OEM, and with the data, before its pipeline is built. Each answer sets a value in that OEM's config. An OEM goes live only when every **required** item has an answer and sign-off. Nothing here is assumed by default. The part to vehicle relationship (section 3) matters most: when trim values aren't specific enough, attaching model numbers is ambiguous.

## How to use it

1. Get two or three real deliveries and the OEM's vehicle data (Chrome and internal DB).
2. Run the profiling scripts in [analysis/](analysis/) for that OEM: model number uniqueness, SKUs per trim, and fitment scope where an output exists.
3. Answer each item below with the OEM's contact, and record the answer, the evidence and who confirmed it.
4. Write the answers into `v3/oems/<oem>/` config. Keep this checklist, filled in, as `v3/oems/<oem>/ONBOARDING.md`.

## 1. OEM and delivery

| # | Question | Options / what to record | Config | Req. |
|---|---|---|---|---|
| 1.1 | Which OEM (manufacturer) is this, and which makes does it deliver? | Hyundai Canada delivers the makes Hyundai and Genesis in one file. The reader layout tells the makes apart | `oem`, `makes` | yes |
| 1.2 | **How do files arrive, and what is one ingestion?** One full file with every model (most OEMs), or one file per model (Honda), sent together or one by one | Every ingestion splits into one batch per model, each promoted on its own (V3-D42). Record whether the OEM wants all-or-nothing instead | `batch_unit`: `model` (default) / `oem` | yes |
| 1.3 | How often do deliveries arrive? | Expected interval | `freshness` | yes |
| 1.4 | How many templates (layouts) are there, and how do we tell them apart? | One reader layout per template, with its content signature | `templates` | yes |

## 2. Vehicle identity

| # | Question | Options / what to record | Config | Req. |
|---|---|---|---|---|
| 2.1 | What does the application use to identify one vehicle of each make? | Vehicle key components, always `make`, `model_year`, `model_number`, plus `package_code` and / or `style_id` where needed | `vehicle_key` (per make) | yes |
| 2.2 | Is the model number unique on its own, per year, or only with a package option code or style? | Evidence: `vehicle_identity.py` (reuse across years, numbers shared by styles) | `vehicle_key` | yes |
| 2.3 | Does the OEM use package option codes (Mazda `AA00`)? Where do they appear: in the vehicle data, the accessory file, or both? | Kept in `package_code`, never mixed with `style_id` | `vehicle.package_code_source` | if used |
| 2.4 | Does the OEM supply model numbers in the accessory file (Mazda)? | yes: matching skipped, numbers verified. no: matched | `fitment.sku_supplied` | yes |

## 3. Part to vehicle relationship

The relationships are defined in [04 §4.2](../semantics/04_ACCESSORY_SEMANTICS.md#42-the-part-to-vehicle-relationship): all trims, trim family, series, fuel type, other attribute, package option, SKU.

| # | Question | Options / what to record | Config | Req. |
|---|---|---|---|---|
| 3.1 | How does the file state fitment? | Layout: trim slots, trim matrix, sheet per trim, model + year, SKU list | reader layout, recipe | yes |
| 3.2 | Which relationships does this OEM use? For each one, how does the file write it? | For each: example values. For instance, Hyundai writes a package as `Lux` in a trim slot; Kia writes `Land AWD GT-Line Pkg` | vocabulary rules for the OEM | yes |
| 3.3 | **Are the trim values specific enough?** When a trim covers several SKUs, does a part named with only that trim fit all of them? | `trim_family` (yes, the OEM always names the narrower constraint when one applies) or `review` (no, trims are too general). Evidence: SKUs per trim, and parts known to be SKU-specific (paint pens, seating-specific mats) | `general_trim_means` ([CL-22](../semantics/08_CODE_LISTS.md#cl-22-general_trim_means)) | yes |
| 3.4 | **How do series relate to fitment?** Series are part of the vehicle configuration (Chrome, internal DB). Does the file name them, and in which column? Is a part named with a series meant for the whole series or a trim within it? Which names are series, trims or packages at this OEM (`N Line`, `X-Line`, `GT-Line`)? | Per series name: its classification and its fitment meaning, with file examples | vocabulary `classify` rules; `fitment.series_means` | yes |
| 3.5 | Are fuel-type variants separate models or a model + powertrain? | `Outlander PHEV` as a model, or `Outlander` + `plug-in hybrid` (V3-Q11) | vocabulary: model rules | yes |
| 3.6 | What does a row with no trim mean? | `data_issue` (orphaned) or `all_trims_of_model` | `blank_trims_mean` ([CL-10](../semantics/08_CODE_LISTS.md#cl-10-blank_trims_mean)) | yes |
| 3.7 | What do the matrix markers mean? | For example `•`, `X`, `S`, `E`, `T`, `N/A` | `fitment_markers` ([CL-09](../semantics/08_CODE_LISTS.md#cl-09-fitment_marker)) | if matrix |

## 4. Duplicate fitment

| # | Question | Options / what to record | Config | Req. |
|---|---|---|---|---|
| 4.1 | When two lines give the same part on the same SKU (example: `Calligraphy` at $302.70 and `Calligraphy HEV` at $319.00), which is right? | `merge_identical`, `narrower_wins` or `block` ([04 §4.5](../semantics/04_ACCESSORY_SEMANTICS.md#45-the-same-part-on-the-same-sku-from-two-statements)) | `duplicate_fitment` ([CL-23](../semantics/08_CODE_LISTS.md#cl-23-duplicate_fitment)) | yes |
| 4.2 | Can the same part appear twice in one delivery (two sheets, two files)? Which one wins? | Same options. Record the cases found | `duplicate_fitment` | yes |

## 5. Columns and layout

| # | Question | Options / what to record | Config | Req. |
|---|---|---|---|---|
| 5.1 | Which header names map to each required column, and every known variant? | Alias list per canonical column. Fuzzy matches are suggestions only | `headers.aliases` | yes |
| 5.2 | Which labels locate the context values (model, year, publication date)? | Label + scan window | reader layout `context` | yes |
| 5.3 | Which placeholder texts mean empty? | `NULL`, `(blank)`, `N/A`… | `null_tokens` | yes |
| 5.4 | Which header names mean something different at this OEM than at others? | For example `Suggested Base Retail Price` (installed price at Hyundai, MSRP at Kia) | `headers.aliases` (this OEM only) | yes |

## 6. Prices, labour and status

| # | Question | Options / what to record | Config | Req. |
|---|---|---|---|---|
| 6.1 | Which column is MSRP, which is dealer net? Currency? | Column per concept; `CAD` / `USD` (V3-Q16, V3-Q17) | `headers.aliases`, `currency` | yes |
| 6.2 | Labour hours: which column, which unit? | Hours, or hours × 100 (VW `laborTime`, V3-Q18) | recipe `parse_number` params | yes |
| 6.3 | Does the OEM provide labour rates? Where? | Sheet and label (Honda `SELECT PROVINCE`), or none (NULL) | `sheet_roles.labour_rate`, `labour_rate` | yes |
| 6.4 | Which signals mean new, outgoing, sell-down, removed? | Column or sheet per status | `part_status` | if any |
| 6.5 | Which OEM-calculated values must stay out of silver? | Installed price, payments, rate inputs | not mapped (bronze only) | yes |

## 7. Out of scope for now

These are deliberately not part of onboarding yet (V3-D43). Whatever an ingestion delivers is processed and served, and issues found in that data go to review.
- Parts or models missing from a new delivery are not tracked.
- No interpretation baseline, and no checking that the OEM writes trims, series and packages the same way across deliveries.

## 8. Sign-off

| Item | Record |
|---|---|
| Who confirmed the answers at the OEM | name, date |
| Who reviewed the config | name, date |
| Parallel run against the current output | rows compared, differences explained |
| Open items | with the date they must be closed |

## Example: the config these answers produce (illustrative values)

```yaml
oem: hyundai
makes: [hyundai, genesis]
batch_unit: model
freshness: { expected_every: 31d }
vehicle_key:
  hyundai: [make, model_year, model_number]
  genesis: [make, model_year, model_number]
fitment:
  sku_supplied: false
  general_trim_means: trim_family   # illustrative: to be confirmed with the OEM
  series_means: trim_family_of_series   # illustrative
  blank_trims_mean: data_issue
  duplicate_fitment: narrower_wins
```
