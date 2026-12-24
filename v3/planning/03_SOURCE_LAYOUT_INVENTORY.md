# 03 — Source Layout Inventory

**Status:** Findings
**Updated:** 2026-12-23
**Links:** [architecture](01_ARCHITECTURE.md) · [decisions](04_DECISIONS.md)
**Summary:** 54 files in `landing_zone/2026/` and `accy_v2/data/landing_zone/` were reviewed. Every sheet was listed, and the first rows of each OEM's main data sheet were read. The OEMs use five different layouts, so bronze captures each sheet whole (a JSON cell grid) and derives row records from it with a reader layout per OEM template, instead of forcing one column structure.

**Not covered:** only the first rows of each sheet were read, so a layout change further down a sheet could be missed. Kia sheets other than `Accy List`, the Honda French master workbook and the Hyundai working-copy file were not examined in detail.

## 1. Five layouts

| # | Layout | OEMs | One row means | Where model / year / trim are |
|---|---|---|---|---|
| 1 | Flat, already atomic | Mazda | part × vehicle code × year | `CarLineCode` = model. `TrimLevel` holds the Mazda **model code** (e.g. `KVSB83AA00`) |
| 2 | Flat, year span + trim slots | Hyundai / Genesis, Kia | part × model × year range | `Model Year From` / `To` columns. Trim names in `Trim 1…Trim 8` |
| 3 | Flat, model + year, no trim | VW | part × model × year | `model`, `Model Year` columns |
| 4 | Matrix, one sheet per model-year | Mitsubishi, Honda 2026 | one part | Model and year from the sheet name or a labelled cell. Trims are column headers, and cells hold markers |
| 5 | One sheet per trim | Honda 2025 (old template) | part on one trim | Sheet name = model code + trim (`RZ2H3SE LX AWD HRV`), plus "Master" matrix sheets |

## 2. Per OEM

| OEM | Sheet to read | Header | Context outside the table | Watch out for |
|---|---|---|---|---|
| **Hyundai / Genesis** | `Hyundai`, `Genesis` (`Master` = both combined) | row 2 | row 1 holds the labour-rate and yearly-rate inputs | Reading `Master` plus the sub-sheets triple-counts. Calculated columns (`Weekly Payment`, `Yearly Rate`, `Labour Rate`). Hidden `Removed P code` / `Removed NLS code` sheets list dropped parts |
| **Kia** | `Accy List` only | row 1 | none | Literal `TBD` part numbers. The `Outgoing Part Flag`, `Sell Down Flag` and `New or Updated Part` columns |
| **Mazda** | `Sheet1` (xlsx) or the CSV | row 1 | none | xlsx stores empty cells as the text `NULL`. The CSV has real blanks, and `TRUE` where the xlsx has `1`. The CSV starts with a BOM |
| **Mitsubishi** | one sheet per model-year (`2026 PHEV`, …) | row 2 | model-year in the sheet name and in A1. Labour rate input in row 1 | The trim columns differ per sheet (PHEV: `ES, SE, LE, SEL, GT, GT-P, GT-N`). Headers contain line breaks (`ES \nS-AWC`). Column positions shift between sheets (Category in column O on one, N on another). Marker `X`. Hidden `2020 RVR` and `Luxwood` sheets |
| **Honda 2026** (`.xlsm`, one file per model) | hidden `*_DATA` sheet | row 7 (trim names on row 6) | model C2, year C3, publication date C4. Row 1 holds numeric column IDs | The visible `APP_EN/FR` sheets are print layouts (100–190 merged cells). Markers `•`, `N/A`, `S`, `E`, `T`. EN and FR are in the same row. Packages list their parts in `Dependancies` / `Exclusions` |
| **Honda 2025** | per-trim sheets and `… Master` sheets | row 1 | model code in the sheet name | Money stored as text (`$ 1,980.00`). Some rows have no part number |
| **VW** | `2026_Acc_Master_Checked FINAL` | row 1 | none | The sheet reports 15,922 columns because of formatting, but data is in 10. Read only the range that holds data. Two part-number columns (`Material`, `Part #`) with different spacing |

## 3. Honda labour rates

The `SELECT PROVINCE` sheet has the same layout in all 23 Honda workbooks:
- **B1** is the selected province, a display setting. It is ignored.
- **From B6 down** is the 11-row province → rate table, under the label "Current Labor Rates" in B4.

The rates are per file, not per delivery:

| Delivery | AB / BC / ON / QC | Files |
|---|---|---|
| 2026-05-04 | 171 / 181 / 160 / 152 | Accord, Civic 4D, Civic 5D, CR-V, HR-V, Odyssey, Passport, Pilot, Prologue |
| 2026-05-04 | 162 / 168 / 150 / 140 | **Prelude, Ridgeline** |
| 2026-04-09 | 162 / 168 / 150 / 140 | HR-V, Civic 4D, Civic 5D, Odyssey, Passport, Prelude, Ridgeline |
| 2026-04-09 | 171 / 181 / 160 / 152 | Accord, CR-V |
| 2026-04-09 | 162 / 165 / 149 / 140 | Pilot, Prologue |
| 2026-08 | 171 / 181 / 160 / 152 | `CRV_2027.xlsm` (contains HR-V 27MY) |

In Prelude, the sheet is hidden.

## 4. Values that need cleaning (all OEMs)

- Float rounding errors (`0.8999999999999999`).
- Non-breaking spaces (`\xa0`) and line breaks inside headers.
- Placeholder text: `NULL`, `(blank)`, `TBD`, `N/A`.
- Booleans as `TRUE`, `1` or `Y`.
- Prices as text with `$` and commas.

## 5. Landing zone hygiene

These are the cases the file manager DB's registration checks (hash, content signature) are meant to catch:

| Case | Example |
|---|---|
| Filename doesn't match the content | `landing_zone/2026/Honda/2026-08/CRV_2027.xlsm` contains HR-V 27MY sheets |
| The same file in two places | the Hyundai MAF file in both `accy_v2/data/landing_zone/hyundai/` and `.../genesis/` |
| A saved copy | `2026_Honda_Accessories-06-2025 - Copy.xlsx` |
| A working copy, not an OEM delivery | `Hyundai_ACCY_2025-09.xlsx` (sheets `Master_template`, `Elantra Master`, `Sheet1`, `Sheet2`, `Hyundai-OG file`) |
| Folders overlap | `accy_v2/data/landing_zone/` partly duplicates `landing_zone/2026/` |
