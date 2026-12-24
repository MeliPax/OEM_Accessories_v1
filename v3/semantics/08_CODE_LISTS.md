# 08 — Code Lists

**Status:** Draft, for review
**Updated:** 2026-12-24
**Links:** [glossary](01_GLOSSARY.md) · [data dictionary](06_DATA_DICTIONARY.md) · [rules](07_BUSINESS_RULES.md)
**Summary:** Every coded value used in v3 tables and configs, with its meaning. A column of type `code` may only hold values from its list here. Adding a value is a contract change.

## CL-01 `sheet_role`
| Value | Meaning |
|---|---|
| `accessory` | Sheet holds accessory rows; read by the accessory run |
| `labour_rate` | Sheet holds a labour rate table; read by the labour-rate run |
| `unused` | Captured, not read by any run |

## CL-02 `source`
| Value | Meaning |
|---|---|
| `chrome_api` | Chrome API (called ADS in accy_v2) |
| `internal_db` | Internal vehicle DB |

## CL-03 `run_type`
| Value | Meaning |
|---|---|
| `capture` | Landing file → `bronze.raw_sheet` |
| `vehicle` | Vehicle pulls → `bronze.raw_vehicle` → `silver.vehicle` |
| `accessory` | `bronze.raw_sheet` → `silver.accessory_fitment` |
| `labour_rate` | `bronze.raw_sheet` → `silver.labour_rate` |
| `publish` | Silver → gold (catalogue merge, matching, labour rates) |

## CL-04 `severity`
| Value | Effect | VW MVP equivalent | accy_v2 equivalent |
|---|---|---|---|
| `info` | Noted in the log only | `info` | — |
| `warn` | Row continues, flag recorded (`_dq_flags`), shown in the run report | `warning` | row warning (DQ report) |
| `quarantine` | Row removed to `ops.quarantine` with a reason | `error` | row excluded + DQ warning |
| `block` | Publish to gold stops; the run fails | `fatal` | sheet `FATAL` (sheet skipped) |

## CL-05 `match_method`
| Value | Meaning |
|---|---|
| `join` | Model number attached by joining canonical values |
| `oem_supplied` | Model number given by the OEM (Mazda), verified against the catalogue |
| `verified_fact` | Attached or accepted through a human-verified fact |

## CL-06 `match_outcome`
| Value | Meaning | Goes to |
|---|---|---|
| `matched` | One or more configurations found, and the statement's attributes decide which | gold |
| `ambiguous` | Several configurations found, and the attributes can't decide | review queue |
| `unmatched` | No configuration found (a missing model number) | review queue |

## CL-07 `file_status`
| Value | Meaning |
|---|---|
| `registered` | In the registry, not yet captured |
| `captured` | In bronze |
| `superseded` | A newer file of the same scope replaced it |
| `rejected_duplicate` | Same content (`sha256`) as an existing file |
| `rejected_unreadable` | Couldn't be read, or content contradicts the upload details |

## CL-08 `change_type`
Against the previous publish of the same gold table.

| Value | Meaning |
|---|---|
| `new` | Business key not in the previous publish |
| `changed` | Same key, different business values |
| `unchanged` | Same key, same content |
| `removed` | In the previous publish, not in this one |

## CL-09 `fitment_marker`
Markers in trim-matrix cells (Mitsubishi, Honda 2026).

| Marker | OEM | Meaning in v3 | OEM's own meaning |
|---|---|---|---|
| `•` | Honda | fits | applies |
| `X` | Mitsubishi | fits | applies |
| `S` | Honda | fits | Standard: comes with the vehicle |
| `E` | Honda | fits | Exchange: replaces standard equipment |
| `T` | Honda | fits | Tire size change |
| `N/A` | Honda | doesn't fit | Not applicable |
| *(empty)* | all | doesn't fit | — |

Part-usage meaning of `S`, `E`, `T` is out of scope (V3-D11).

## CL-10 `blank_trims_mean`
Per OEM, in config.

| Value | Meaning | OEMs |
|---|---|---|
| `data_issue` | A record with no trim is an orphaned record (quarantine) | Kia (Kia R-08) |
| `all_trims_of_model` | Expand to every trim offered for the model and year; tag `trims_assumed_all` | none yet |

## CL-11 `part_status`
| Value | Meaning |
|---|---|
| `in_development` | Not yet available (Kia `TBD`) |
| `new` | Newly introduced |
| `active` | Default |
| `outgoing` | Being discontinued |
| `sell_down` | Remaining stock being sold off |
| `removed` | Listed as removed |

## CL-12 `province`
`AB`, `BC`, `MB`, `NB`, `NL`, `NS`, `ON`, `PE`, `QC`, `SK`, `YT`. Also `NT`, `NU` for completeness; not in Honda files today.

| Source spelling | Value |
|---|---|
| `PEI` (Honda) | `PE` |

## CL-13 `sensitivity`
| Value | Meaning | Examples |
|---|---|---|
| `pub` | Can be served to any application user | names, MSRP, fitment |
| `int` | Internal business data; served only with permission | `dealer_net` |
| `res` | Restricted; not served by the API | bronze `data` (contains unused business data such as Kia sales figures) |

## CL-14 `reason_code`
Used in `ops.quarantine`, `ops.issue` and `ops.review_queue`. Format: `<stage>.<what>`. Default severities can be overridden per OEM in config.

| Code | Default severity | Meaning | Rule |
|---|---|---|---|
| `capture.formula_without_value` | warn | Formula cells with no saved value | BR-CAP-02 |
| `capture.size_limit` | warn | Sheet stopped at the size limit | BR-CAP-01 |
| `layout.fallback_used` | warn | Value found by keyword scan, not position | BR-LAY-01 |
| `layout.required_value_missing` | block | Required context or header not found | BR-LAY-02 |
| `header.unmapped` | info | Source header no canonical column claimed | BR-LAY-03 |
| `header.required_missing` | block | Required canonical column not found | BR-LAY-03 |
| `value.part_number_format` | quarantine | Part number breaks the configured pattern | BR-PN-02 |
| `value.in_development` | warn | `TBD` part number or in-development comment | BR-ACC-04 |
| `value.out_of_range` | quarantine | Number outside the configured range | BR-VAL-01 |
| `value.year_out_of_window` | info | Model year outside the year window (row dropped from scope) | BR-VAL-02 |
| `record.incomplete` | quarantine | Essential column blank and not fillable | BR-DQ-02 |
| `record.duplicate` | info | Repeated record removed | BR-DQ-04 |
| `fitment.orphaned_record` | quarantine | No trim stated | BR-FIT-01 |
| `fitment.repeated_trim` | info | Same trim twice in one record; removed before expanding | BR-FIT-02 |
| `fitment.model_unknown` | quarantine | Model not in the vocabulary for the make | BR-FIT-03 |
| `match.no_vehicle` | quarantine → review | No configuration for the key | BR-MAT-02 |
| `match.year_after_last_known` | quarantine → review | Catalogue doesn't have the year yet | BR-MAT-02 |
| `match.year_before_first_known` | quarantine → review | Year before the catalogue's first year | BR-MAT-02 |
| `match.trim_not_offered` | quarantine → review | Trim not in the offering for that year | BR-MAT-02 |
| `match.several_configurations` | quarantine → review | Ambiguous | BR-MAT-03 |
| `match.model_number_not_in_catalogue` | quarantine → review | OEM-supplied number (Mazda) not found | BR-MAT-04 |
| `catalogue.duplicate_key` | info | The same record twice in one source (exact duplicate, first kept) | BR-VEH-01 |
| `catalogue.number_two_descriptions` | warn | A model number with two descriptions in one year | BR-VEH-02 |
| `rate.differs_in_delivery` | warn | Files in one delivery carry different rate tables | BR-PRC-02 |
| `drift.threshold` | warn | Data drift beyond a threshold | BR-DQ-05 |

## CL-15 `review_status`
| Value | Meaning |
|---|---|
| `open` | Waiting for a decision |
| `resolved` | Fixed (vocabulary, catalogue or config); the next run re-matches |
| `accepted` | Confirmed as correct as-is with a human-verified fact (e.g. never offered), or a vehicle change approved |
| `rejected` | A vehicle change not approved: gold keeps the current values |

## CL-16 `header_match_method`
| Value | Meaning |
|---|---|
| `alias` | Header equals a configured alias of the column after normalization (case, spaces, punctuation). The only way a column is mapped |
| `suggested` | Not mapped. A fuzzy match proposes the column (score recorded) for a person to add as an alias |

A required column with no alias match blocks the file. Fuzzy matching never maps a column on its own (V3-D07).

## CL-17 `publish_status`
The status of one gold batch (one batch unit, table × OEM × model, from one ingestion). The API reads only `valid` batches.

| Value | Meaning |
|---|---|
| `staged` | Appended; checks running. Not visible to the API |
| `valid` | Checks passed and promoted. The one batch the API serves for that unit |
| `invalid` | Was valid; a later batch was promoted. Kept as history and can be made valid again (rollback) |
| `rejected` | Checks failed; never served. Kept for diagnosis |

## CL-18 `currency`
`CAD` (default, To confirm, V3-Q16).

## CL-19 `fitment_scope`
The narrowest part to vehicle relationship a fitment statement names ([04 §4.2](04_ACCESSORY_SEMANTICS.md#42-the-part-to-vehicle-relationship)).

| Value | Relationship | Example |
|---|---|---|
| `model_year` | All trims | VW Golf GTI 2024 |
| `trim` | Trim family | Hyundai Palisade `Calli` |
| `series` | Series | Hyundai `N Line` (where it is a series) |
| `powertrain` | Fuel type | Hyundai `Calli HEV` |
| `attribute` | Other attribute: drivetrain, seating, body, engine | Kia `Land AWD` |
| `package` | Package option | Hyundai Ioniq 5 `Lux`; Mazda `AA00` |
| `sku` | SKU | Mazda `KVSB83AA00` |

## CL-20 `review_item_type`
| Value | Meaning |
|---|---|
| `match` | A fitment statement that couldn't be resolved |
| `vehicle_change` | A Chrome change to a vehicle already in gold, waiting for approval (BR-VEH-07) |

## CL-21 `issue_kind`
The `kind` column of `ops.issue`.

| Value | Meaning |
|---|---|
| `dq` | A DQ rule result |
| `layout_drift` | A label or header found somewhere other than in the previous delivery |
| `capture` | A capture warning (formula without value, size limit, empty sheet) |
| `profile_drift` | A column profile changed beyond its threshold against the previous delivery |
| `interpretation_drift` | Deferred (out of scope for now, V3-D43): a delivery that departs from the OEM's confirmed interpretation |

## CL-22 `general_trim_means`
Per OEM, set at onboarding. What a statement means when it names only a trim and the trim covers several SKUs ([04 §4.3](04_ACCESSORY_SEMANTICS.md#43-when-trim-values-are-too-general)). No default.

| Value | Meaning |
|---|---|
| `trim_family` | The part fits every SKU of the trim |
| `review` | The statement goes to review until it is narrowed or confirmed |

## CL-23 `duplicate_fitment`
Per OEM, set at onboarding. What happens when two statements give the same part on the same SKU ([04 §4.5](04_ACCESSORY_SEMANTICS.md#45-the-same-part-on-the-same-sku-from-two-statements)). No default.

| Value | Identical rows | Rows that differ |
|---|---|---|
| `merge_identical` | merged | publish blocked, both lines listed |
| `narrower_wins` | merged | the statement with more constraints wins; equally narrow → blocked |
| `block` | blocked | blocked |
