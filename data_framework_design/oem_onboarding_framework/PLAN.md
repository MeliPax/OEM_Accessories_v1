# Plan: complete the spec (step 1) and define the reports (step 2)

**Status (2026-12-04):** steps 1–7 done. One change from the plan below: to keep the system lean, the
new tables are sections inside three spec files instead of separate files:
`spec/data_elements.yaml` (what data), `spec/assessment_rules.yaml` (how it's judged),
`spec/assessment_process.yaml` (how it runs, including the report). OEM settings: `oem_settings/<oem>.yaml`.
Kia answer key: `assessment_results/kia/expected_assessment_results.yaml`. Index: `framework_index.yaml`.
Open items: section 5, the "TO CONFIRM" values, and the two conflicts in section 1.

**Renamed (2026-12-04)** to descriptive, industry-standard names (ISO/IEC 11179, DAMA-DMBOK): e.g.
coverage → completeness, quality checks → data quality rules (named as what good data looks like),
element groups → data element categories. The plan below keeps its original names; `framework_index.yaml`
has the current ones. Data quality rules are now tagged with a dimension (completeness, validity,
uniqueness, consistency).
**Goal:** a configurable assessment system that profiles OEM data, runs quality checks, and tells the team whether the data is ready to integrate.

**Decisions (2026-12-04)**
1. Use the same names as `accy_v2` (`oems/*/config/schemas/upstream.yaml`) where the meaning is the same.
2. Default checks come from the data type; elements list only extra checks.
3. Reports: one Excel workbook per assessment.

---

## 1. Naming alignment with accy_v2

| accy_v2 upstream.yaml | Spec today | Plan |
|---|---|---|
| `detect_by_keyword.must_have` (all words) | `aliases.keywords` (list of word sets) | **Adopt** `detect_by_keyword`. Most of our sets fit: `[[labour, hours], [labor, hours], [install, hours]]` = `must_have: [hours]` + `must_have_one_of: [labour, labor, install]` |
| `detect_by_keyword.must_have_one_of` | — | **Adopt** |
| `detect_by_keyword.must_not_have` | `aliases.exclude` | **Adopt** (rename) |
| — | `aliases.include` (exact names) | **Keep**, renamed `exact_names`: accy_v2 has no exact match; it gives high-confidence matches |
| `expected_data_type: string / integer / float` | — | **Adopt the name.** Values come from a new `data_types` table (identifier, text, integer, decimal, year); each declares its accy_v2 base type |
| `completeness_threshold: 0.8` (one fraction) | `coverage_profile` (target + minimum) | **Keep profiles** (we need the warning band). Note: `minimum_pct / 100` = accy_v2 `completeness_threshold` |
| `required` | `required` | Same |
| `description` | `description` | Same |
| `transformation: uppercase` | — | **Adopt the name** for element transformations. Note the conflict: Kia R-01a says part numbers are never changed, including case |
| `rename_to_canonical: PartNumber` | element key `part_number` | **Later.** Only needed when an assessment config becomes a pipeline config |
| `validation_gates.column_detection_threshold: 0.8` | `header_check.min_required_elements_matched: 5` | **Adopt** as a fraction of required elements |
| `validation_gates.minimum_data_rows` | — | **Adopt** |
| `sheet_validation.trim_table.column_pattern: "^trim[\\s_]\\d+$"` | `multiple_trim_columns` pattern `^trim_\d+$` | Same meaning (ours runs on the cleaned header). Keep ours |

**Matching difference to settle:** accy_v2 matches keywords as **substrings**; the spec uses **whole words**. Whole words are safer (`en` won't match inside `description`), but the two must behave the same before a config moves from assessment to pipeline. Proposal: whole words in the framework; flag it to whoever owns `column_mapper.py`.

---

## 2. Spec changes (step 1)

### Changed files

| File | Change |
|---|---|
| `elements.yaml` | `aliases` → `exact_names` + `detect_by_keyword`; add `expected_data_type`; drop the default checks from `quality_checks` (keep extras only); add `check_params` (overrides); add `transformations` (e.g. msrp → normalize_currency) |
| `representations.yaml` | Same alias renaming |
| `quality_checks.yaml` | Each check gets `scope` (value / row / across_rows / column), `issue_type`, `params` (defaults) and `enforce`. Add the multi-row checks below |
| `process.yaml` | Add `blank_values`, `placeholder_values`, `validation_gates`; replace the named recommendation conditions with the severity rule |
| `coverage_profiles.yaml` | No change |
| `framework.yaml` | New tables and relations |

### New files

| File | Key | Holds | Points to |
|---|---|---|---|
| `data_types.yaml` | type | base type (accy_v2), default checks, profiling metrics | quality_checks, profiling_metrics |
| `severities.yaml` | severity | effect on readiness | — |
| `issue_types.yaml` | issue type | stage, severity, description, suggested action | severities |
| `profiling_metrics.yaml` | metric | what it measures, which base types it applies to | — |
| `reports.yaml` | sheet | the workbook layout (section 3) | issue_types, elements |

### How checks reach an element
```
element.expected_data_type ─▶ data_types.default_checks ┐
element.required: true     ─▶ required_field_exists      ├─▶ checks run on the element
every element              ─▶ coverage_threshold         │
element.quality_checks     ─▶ extra checks only          ┘
each check ─▶ issue_type ─▶ severity ─▶ readiness effect
```

### Checks by scope (Kia finding each one would catch)

| Scope | Check | Issue type | Kia |
|---|---|---|---|
| column | coverage_threshold | coverage_below_minimum / _target | A1, B3 |
| column | required_field_exists | missing_required_column | — |
| value | numeric_value, value_in_range | invalid_number, value_out_of_range | A3 |
| value | valid_year | invalid_year | A9 |
| value | pattern_match (part number) | invalid_format | A6, A7 |
| value | placeholder | placeholder_value | A5 |
| row | year_order (from ≤ to) | year_range_reversed | A8 |
| row | no_repeated_value (trim columns) | repeated_value_in_row | A10 |
| row | not_greater_than (dealer_cost ≤ msrp) | value_relation_broken | R-05 question |
| across rows | unique_on_key | duplicate_record | A11 |
| across rows | consistent_per_part (labour hours, descriptions) | conflicting_values | A2, B1 |

### Readiness rule (replaces the named conditions)
```yaml
severities:
  critical: {effect: not_ready}              # missing_required_column, unsupported_file_structure
  high:     {effect: ready_with_conditions}  # coverage_below_minimum, conflicting_values, ...
  medium:   {effect: report}
  info:     {effect: report}
# any critical -> not_ready ; else any high -> ready_with_conditions ; else ready
```

---

## 3. Reports (step 2): `assessments/<oem>/<date>/assessment.xlsx`

| # | Sheet | Columns | Reader |
|---|---|---|---|
| 1 | Summary | result, deciding issues, score by element group, issue count by severity | team / decision |
| 2 | Intake | file, sheet, header row + check, rows, columns, input pattern | analyst |
| 3 | Mapping | element, required, source column, method, confidence, status; then unmapped and ambiguous columns | analyst |
| 4 | Coverage | element, group, filled / total, %, target, minimum, status | team |
| 5 | Profile | every column: inferred type, fill %, distinct, top 5 values, min/max, length, value shapes | analyst |
| 6 | Issues | ID, issue type, severity, element, check, rows affected, % rows, example Excel rows, example values, suggested action | team |
| 7 | Issue rows | Excel row, issue ID, row snapshot (same fields as `DQLogger` records) | evidence |
| 8 | Transformations | transformation, triggered by, rows affected | engineering |

Sheet 6 follows the Kia findings summary the team already used (finding, how many, status, examples).

---

## 4. Order of work
1. Naming alignment (section 1) in `elements.yaml` and `representations.yaml`.
2. New reference tables: `data_types`, `severities`, `issue_types`, `profiling_metrics`.
3. `quality_checks.yaml` with scopes, params and issue types; drop the default checks from elements.
4. `process.yaml`: blank / placeholder values, validation gates, readiness rule.
5. `reports.yaml`.
6. Split `oems/kia.yaml`: settings stay there; the hand-written results move to `assessments/kia/` as the expected output.
7. Reference check after each step: every reference resolves, no duplicate keys.

**Done when:** every Kia finding in the table above maps to a check and an issue type, and the expected Kia workbook (sheets 1–8) can be filled in by hand from the spec and the manual findings.

---

## 5. Still brainstorming (not in this plan yet)

| Idea | Why | Question |
|---|---|---|
| **Compare with the previous assessment** of the same OEM | OEMs resend files; a change in structure or a drop in coverage is the main maintenance risk | Worth adding to sheet 1 as "changes since last file"? |
| **Reference data** (model names vs vehicle catalogue / model availability) | A model we can't match blocks integration (Kia R-07, F4) | Stage after quality, or a later version? |
| **Spec check before each run** | Catches a broken reference or a misspelled check name before it gives a wrong result | Part of the system, or a separate tool? |
| **Header row search** when row 1 fails | Some sheets have titles above the headers (Kia: TuxMat, Remote Starters) | Search automatically, or always ask the analyst? |
| **Numeric limits and year range values** | Kia R-05 left them TBD | Who sets them, and do they live in the shared spec or per OEM? |
| **Part number case** | accy_v2 uppercases part numbers; Kia R-01a says never change them | Which rule wins? |
| **Large files** | Kia's wiper sheet has 27k rows | Profile everything, or sample above a size? |
