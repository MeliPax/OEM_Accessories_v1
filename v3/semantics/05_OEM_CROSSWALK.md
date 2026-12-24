# 05 — OEM Crosswalk

**Status:** Draft, for review
**Updated:** 2026-12-23
**Links:** [accessory semantics](04_ACCESSORY_SEMANTICS.md) · [source layouts](../planning/03_SOURCE_LAYOUT_INVENTORY.md) · [glossary](01_GLOSSARY.md)
**Summary:** For each concept, what each OEM provides and under which source name or position. It is built from the header rows of the files in `landing_zone/2026/` and the accy_v2 `upstream.yaml` keyword configs. It is the starting point for every reader layout and recipe.

**Files read:**
- Hyundai / Genesis: `2026-2-1 HACC MAF DIST - Final.xlsx`, sheet `Master`.
- Kia: `KIA 202604 Accessories Application Chart.xlsx`, sheet `Accy List`.
- Mazda: `20260804_MazdaAccessoryFeed.xlsx` and `Mazda_accessory_feed.csv`.
- Mitsubishi: `Accessory Guide - February26.xlsx`, sheet `2026 PHEV`.
- Honda 2026: `Accord.xlsm` (2026-05-04), sheet `26MY_ACCORD_DATA`.
- Honda 2025: `2025 Honda Accessories - June25.xlsx`.
- VW: `VW - MY26 Accessories_Master File -2.23.2026.xlsx`.

Legend: **name** = source header · *(position)* = found outside the table · — = not provided · ? = present but meaning To confirm.

## 1. Identity and text

| Concept | Hyundai / Genesis | Kia | Mazda | Mitsubishi | Honda 2026 | Honda 2025 | VW |
|---|---|---|---|---|---|---|---|
| [part_number](01_GLOSSARY.md#acc-02-part-number) | **Part Number** | **Part Number** | **PartNumber** | **Part Number** | **Part Number / Kit Part Number** and **Part Number** (HAC) | **Part** / **Part Number** | **Part #** and **Material** |
| [accessory_name_en](01_GLOSSARY.md#acc-06-accessory-name-and-description) | **Accessory Description (EN)** | **Accessory Description (EN)** | **AccessoryName** | **English Description** | **Item Name English** | **Description** | **English Description** |
| accessory_name_fr | **Accessory Description (FR)** | **Accessory Description (FR)** | **AccessoryNameFR** | **French Description** | **Item Name French** | — (separate FR master workbook) | **French description** |
| marketing_description_en / fr | — | — | **AdditionalDescriptionEn / Fr** | — | **Description English / French** | — | — |
| [comment_en](01_GLOSSARY.md#acc-07-comment) | **Comments (EN)** | **Comments/Notes (EN)** | **RestrictionEn** | **Remarks** | **Comments English** | **Comments** | — |
| comment_fr | **Comments (FR)** | **Commentaire / Remarques (FR)** | **RestrictionFr** | — (Remarks is EN only) | **Comments French** | — | — |
| [category](01_GLOSSARY.md#acc-08-accessory-category) | **Accessory Category (EN / FR)** | **Accessory Category (EN / FR)** | — | **Category** (EN) | flag columns (Safety & Exterior Protection, Winter Season…) | — | **Int or Ext** |
| [group](01_GLOSSARY.md#acc-09-accessory-group) | **Accessory Group (EN / FR)** | **Accessory Group (EN / FR)** | — | — | flag columns (Wheels, Charging, Featured…) | — | **categoryParentName** |

## 2. Fitment

| Concept | Hyundai / Genesis | Kia | Mazda | Mitsubishi | Honda 2026 | Honda 2025 | VW |
|---|---|---|---|---|---|---|---|
| [model](01_GLOSSARY.md#veh-02-model) | **Model** | **Model** | **CarLineCode** (code, `MX30`) | *(sheet name / A1)* | *(C2, right of "Model Name")* | sheet name | **model** |
| [model_year](01_GLOSSARY.md#veh-03-model-year) | **Model Year From / To** | **Model Year From / To** | **ModelYear** | *(sheet name)* | *(C3, right of "Model Year")* | **Year** | **Model Year** |
| [trim](01_GLOSSARY.md#veh-04-trim) | **Trim 1 … Trim 8** (names) | **Trim 1 … Trim 8** (names) | — | trim columns (`ES`, `SE` …), marker `X` | trim columns (row 6 names), markers `•` `N/A` `S` `E` `T` | sheet name (per-trim sheets) | — |
| [model_number](01_GLOSSARY.md#veh-07-model-number) | — | — | **TrimLevel** (`KVSB83AA00`) | — | — | **Model** column / sheet name code? | — |
| publication date | — | — | — | — | *(C4, right of "Publication Date")* | — | — |
| v2 lookup used | yes | (v3 pilot) | no (`use_model_lookup: false`) | yes (v2 config comment) | (Honda v2 scaffold) | — | VW MVP lookup |

## 3. Prices, labour, status

| Concept | Hyundai / Genesis | Kia | Mazda | Mitsubishi | Honda 2026 | Honda 2025 | VW |
|---|---|---|---|---|---|---|---|
| [msrp](01_GLOSSARY.md#prc-01-msrp) | **MSRP** | **Suggested Base Retail Price**? | **MSRP** | **MSRP $** | **List Price**? | **Price**? | — |
| [dealer_net](01_GLOSSARY.md#prc-02-dealer-net) | **DNET** | **Dealer Cost** | — | **DNP $** | **Dealer Net** | **Cost**? | — |
| [labour_hours](01_GLOSSARY.md#prc-03-labour-hours) | **Suggested Labour Hours** | **Suggested Labour Hours** | **StandardInstallTime** | **Install Time** | **FRT**? | **Hours** | **Labour in hours** (+ **laborTime** ×100) |
| [labour rate](01_GLOSSARY.md#prc-04-labour-rate) | input cell row 1 (not extracted) | — | — | input cell row 1 (not extracted) | **SELECT PROVINCE** sheet, per province | — | — |
| [part_status](01_GLOSSARY.md#acc-10-part-status) | **New Part SOS**, **Outgoing Part Flag**, **MAF Update**?, `Removed …` sheets | **New Part SOS**, **Outgoing Part Flag**, **Sell Down Flag**, **New or Updated Part** | — | "green cell indicates changes" (formatting only) | `NEW` in column A | — | — |
| [bundle_code](01_GLOSSARY.md#acc-04-bundle-code) | **PKG Code** | **PKG Code** | — | — | — | — | — |
| [residual value](01_GLOSSARY.md#prc-08-residual-value) | — | — | **PartResidualVal**? | — | **Residual-ized $**? | — | — |

## 4. Bronze only (not carried to silver)

| OEM | Columns / sheets left in bronze | Why |
|---|---|---|
| Hyundai / Genesis | `Labour Rate`, `Suggested Base Retail Price`, `Yearly Rate`, `Weekly Rate`, `#of Payments`, `Weekly Payment`; `ENFR` sheet | OEM-calculated values (V3-D10) |
| Kia | `Focus List`, `MOS`, `Rolling 12`; all sheets except `Accy List` | not needed (V3-D15); `MOS` / `Rolling 12` look like sales figures: meaning To confirm (V3-Q23) |
| Mazda | `ModelPartsID`, `IsPopular`, `DisplayOrder`, `PartResidualVal` | not needed for fitment |
| Mitsubishi | `Image`, `Install Sheet`, `Labour Rate`, `Installed Price`; `Luxwood` sheets | links, calculated values; Luxwood looks like a third-party brand |
| Honda 2026 | `Residual-ized $`, `Install Price`, `Display Order`, `SiteCore`, `Overlay 1–8`, category flags, `Dependancies`, `Exclusions`; `APP_EN/FR`, `SELL_EN/FR`, `Hierarchy`, `Sell Sheet Formula` sheets | calculated values, web publishing fields, print layouts, package components (out of scope) |
| VW | hidden `MY25 …` sheets | earlier model-year working sheets |

## 5. What this tells us

1. **The common core holds:** every OEM provides a part number, an English name, a model and a year. French names are missing only for Honda 2025, which has a separate FR workbook.
2. **Fitment granularity differs:** trim names (4 OEMs), model numbers (Mazda), model + year only (VW).
3. **Prices aren't universal:** VW's master has no MSRP or dealer price, and Mazda has no dealer price (V3-Q22).
4. **The same concept has five or more names** (dealer net, MSRP, labour hours). This is why header resolution maps to glossary terms, not to OEM column names.
6. **The same name can mean two concepts.** `Suggested Base Retail Price` is a calculated installed price at Hyundai (MSRP + hours × rate) and the retail price at Kia. Ambiguous headers are mapped per OEM only, never in the shared header keywords.
5. **Several meanings are unconfirmed** (`?` above). Each is an open question in [../planning/04_DECISIONS.md](../planning/04_DECISIONS.md).
