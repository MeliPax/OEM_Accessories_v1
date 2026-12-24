# 07 — Vehicle Identity and Fitment Scope: Analysis

**Status:** Evidence for review
**Updated:** 2026-12-24
**Links:** [vehicle semantics](../semantics/03_VEHICLE_SEMANTICS.md#3-vehicle-identity-per-make) · [accessory semantics](../semantics/04_ACCESSORY_SEMANTICS.md#4-fitment-statements-and-fitment-scope) · [design review](06_DESIGN_REVIEW.md)
**Summary:** Two questions, answered from the data. (1) What identifies one vehicle SKU? It differs by make. The model number alone is enough for Honda. Hyundai and Kia need the model number plus the year. Mazda needs the model code plus a package code. Mitsubishi needs the model number plus the Chrome style. (2) How specific is fitment? Most parts fit a whole model or whole trims. 0–8% fit only some vehicles within a trim, and every one of those cases is stated in the source: a package name in a trim slot, or a SKU list. The definitions that follow from this are in the semantics docs. This page holds the evidence.

## 1. Sources and method

| Question | Data | Script |
|---|---|---|
| Vehicle identity | `accy_v2/model_lookup/db/db_vehicle_models.csv` (12,603 rows, all makes); Chrome sample response `accy_v2/model_lookup/chrome_api/sample_responses/ads_sample_2026_Hyundai_Elantra_*.json` | [analysis/vehicle_identity.py](analysis/vehicle_identity.py) |
| Fitment scope | Latest v2 outputs: `accy_v2/output/ready_to_upload/{hyundai,genesis,mazda,mitsubishi}/`, `ready_to_upload/2026/Honda/` (one row per part per vehicle); source files in `accy_v2/data/landing_zone/hyundai/` | [analysis/fitment_scope.py](analysis/fitment_scope.py) |

Run either script with the repository root as its argument.

**Caveats:**
- The vehicle DB mixes Chrome-shaped rows with older rows, and 878 rows are exact duplicates. Duplicates are removed before counting.
- The style ID sits in `Package` in some rows and in `Style_ID` in others. The script reads it from either column.
- Fitment is measured on v2 *output*, so it reflects v2's matching as well as the source. Kia and VW have no v2 output. Kia's source form is described from `source_code/KIA/KIA_DATA_RULES.md`, VW's from `source_code/VW/ARCHITECTURE.md`.

## 2. Vehicle identity

### 2.1 What Chrome says

In a Chrome response, one **style** (`id`, for example `481251`) is one orderable configuration. `mfrModelCode` (`ELCS4V2BES00`) is a field of the style. Several styles can carry the same code.

### 2.2 How unique a model number is, per make

| Make | Model numbers | Reused in another year | (year, number) shared by several Chrome styles | What is shared |
|---|---|---|---|---|
| Honda | 245 | **0%** | **0%** | — |
| Mazda | 387 | 0% | 1% | Model code shared by packages: CX-50 2024 `JXTM84` = GT Turbo (package `AA00`) and Meridian Edition (`MP00`) |
| Kia | 823 | 4% | 0% | Reuse before 2025 (Sedona LX FWD `A9B8J5A1JDD359`, 2019–2021). Special editions share a number (Sportage 2020 LX and LX Anniversary `D9W5L6A1FDD002`) |
| Hyundai | 341 | **61%** | 0% | Same number across years (Elantra `EL74DF16DO20`, 2023–2025) |
| Genesis | 127 | 58% | 2% | Matte paint has its own number. The 2% are DB rows with crossed descriptions (GV80 2024 Advanced ↔ Prestige), a DB error |
| Mitsubishi | 51 | 61% | **10%** | Packages and gearboxes share a number: Eclipse Cross 2019 `CE45-G` = SE, SE w/Tech, SE Black Edition. Mirage 2019 `CG44-A` = ES Manual, ES CVT, ES Plus |
| Volkswagen | 159 | 60% | not measurable (no style IDs in the DB) | — |
| *Not in scope:* Chevrolet, Ford, Jeep, Volvo | | 29–93% | 44–84% | Model number is a body/line code |

### 2.3 What the v2 exports already use as the vehicle key

The application loads these files, so their columns show what it treats as one vehicle:

| OEM | Columns that identify the vehicle in the v2 export |
|---|---|
| Honda | `Model` (`FL2H9VEN`) |
| Hyundai, Genesis | `Model` + `Package` (holds the style ID) |
| Mazda | `Model` (`MXLH85`) + `Package` (`AA00`). The accessory feed writes both as one value, `KVSB83AA00` |
| Mitsubishi | `Model` (`COEV-B`) + `Style` (`483107`) + `Package` |

### 2.4 Conclusion

The model number has a different granularity per make, so the key that identifies a SKU must be configured per make. One shape covers every case:

```
vehicle_key = (make, model_year, model_number [, package_code] [, style_id])   components per make
```

| Make | Extra key component | Why |
|---|---|---|
| Honda | empty | Model number is unique on its own. `model_year` is kept in the key for uniformity |
| Hyundai, Genesis, Kia, VW | empty | Unique within a year |
| Mazda | package code (`AA00`) | The SKU is model code + package code |
| Mitsubishi | style ID | Packages and gearboxes share a model number |

Package option code and style ID are kept as two separate values (V3-D38). Hyundai and Genesis keep the style ID as a column, outside the key.

## 3. Fitment scope

### 3.1 How specific fitment is

For every part × model × year in the v2 outputs:

| OEM | Part-model-years | Fits every vehicle of the model-year | Fits whole trims, not all | Fits some vehicles within a trim | Vehicles per trim |
|---|---|---|---|---|---|
| Hyundai | 3,404 | 73% | 24% | 2% | 2.0 |
| Genesis | 1,523 | 85% | 14% | 1% | 1.3 |
| Mitsubishi | 1,358 | 81% | 19% | 0% | 1.0 |
| Mazda | 2,032 | 87% | 5% | 8% | 1.5 |
| Honda 2026 | 489 | 60% | 40% | 0% | 1.0 |
| VW | — | 100% by construction (no trim fitment) | — | — | — |

Where a trim has one vehicle (Mitsubishi, Honda), "within a trim" can't occur, because trim and SKU are the same.

### 3.2 What the within-trim cases are

| OEM | Paint / colour | Powertrain / drivetrain | Other (seating, interior layout, rows) |
|---|---|---|---|
| Hyundai | 15 | 18 | 48 (floor mats with/without sliding console) |
| Genesis | 0 | 0 | 8 (floor mats "7 passenger") |
| Mazda | 31 | 0 | 127 (floor liners 2nd / 3rd row, wheels) |

How the source states them:
- **Hyundai: a package name in a trim slot.** Ioniq 5 2024 touch-up pen `000HCPNM9U` lists trims `Lux` and `Ult` (`2026-8-1 HACC MAF DIST - 08102026.xlsx`, Master row 821). `Lux` isn't a trim: it is the Luxury package on Preferred AWD Long Range. So the part fits 4 of the 8 Preferred vehicles.
- **Mazda: SKUs listed directly.** Touch-up pen `000088016441W` for the CX-90 2024 fits `WXLF84` with packages `AA00`, `CC00` and `EP00`, but not `EP01`. The package code carries colour and seating.
- **Kia: trim + package + drivetrain in one value.** Example: `Land AWD GT-Line Pkg` (Kia R-17).

In every case the narrowing is written in the source. Nothing is inferred from the part's name.

### 3.3 Conclusion

The OEMs state fitment at five levels, from widest to narrowest. Each level adds one constraint:

| Scope | The statement names | Example |
|---|---|---|
| `model_year` | model + year | VW Golf GTI 2024; a blank trim read as `all_trims_of_model` |
| `trim` | + one or more trims | Hyundai Palisade 2024 `Pref`, `Urban`, `Calli` |
| `powertrain` / `attribute` | + a fuel type or other attribute stated with the trim | Hyundai `Calli HEV`; Kia `Land AWD` |
| `package` | + a package | Hyundai Ioniq 5 `Lux`; Kia `GT-Line Pkg` |
| `sku` | the vehicle SKUs themselves | Mazda `KVSB83AA00` |

**One resolution rule serves all five (Proposed):** a statement fits every vehicle of that make, model and year that satisfies *every* constraint the statement names. Constraints it doesn't name don't narrow it. For this to work, the vocabulary has to classify each token in a trim slot as a trim, a package or an attribute. `Lux` → package on Hyundai Ioniq 5 is that kind of rule. A token it can't classify sends the statement to review.

## 4. Follow-ups

| ID | Question |
|---|---|
| V3-Q26 | Mazda: is `TrimLevel` always 6 characters of model code + 4 of package code? |
| V3-Q27 | Exterior colour isn't a vehicle attribute in v3. Colour-specific parts arrive as package or SKU statements. Does any OEM state colour on its own? |
| V3-Q21 | Honda 2026 exports carry one model number per trim (`FL2H9VEN`). Same pattern as the 2025 sheet-name codes (`RZ2H3SE`), which supports "yes". Still to confirm |
