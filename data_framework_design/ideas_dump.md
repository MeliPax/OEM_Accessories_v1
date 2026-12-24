# OEM Data Onboarding & Analysis Framework

## Project Context, Design Decisions, Canonical Model, and Next Steps

**Status:** Framework Design Phase Complete
**Next Phase:** Validation & Pilot Testing

---

# Objective

Create a repeatable, rule-driven OEM onboarding framework that evaluates incoming OEM accessories data before engineering work begins.

The goal is not merely to assess data quality.

The goal is to answer:

> Can this OEM data be successfully integrated into the OEM Accessories platform, and do we have enough information for Engineering to build the pipeline without additional discovery?

The framework must:

- Standardize OEM onboarding.
- Reduce analyst subjectivity.
- Produce concise, table-based deliverables.
- Support automation.
- Scale as more OEMs and entities are added.
- Be driven by a YAML specification.

---

# Problem Context

OEMs provide accessory fitment data in:

- Excel (.xlsx)
- CSV

These are currently the only supported formats.

The challenge:

- Column names differ across OEMs.
- Structures differ across OEMs.
- Data arrives as text in most cases.
- Data can be normalized or highly aggregated.
- Transformation requirements vary significantly.

Examples:

## Example A - Atomic Structure

| Part Number | Model | Year | Trim |
| ----------- | ----- | ---- | ---- |
| ABC123      | Civic | 2025 | EX   |

Already normalized.

---

## Example B - Aggregated Structure

| Part Number | Model | Year Range | Trim1 | Trim2 | Trim3 |
| ----------- | ----- | ---------- | ----- | ----- | ----- |
| ABC123      | Civic | 2020-2025  | EX    | LX    | Sport |

Requires normalization before analysis.

---

# Major Design Shift

Initially the effort was framed as:

```text
Data Quality Assessment
```

After reviewing the actual business goal, the framework evolved into:

```text
OEM Integration Readiness Assessment
```

The primary business question became:

> Do we have enough confidence to spend engineering effort building and maintaining this OEM integration?

---

# Final Framework Philosophy

```text
OEM File
      ↓

Compare Against

      ↓

Canonical OEM Accessories Model

      ↓

Coverage Assessment

      ↓

Mapping Assessment

      ↓

Transformation Assessment

      ↓

Readiness Recommendation

      ↓

Engineering Handoff
```

Everything is assessed against a canonical model.

---

# Five-Gate Framework

## Gate 1: Data Signature Validation

Question:

> Did we receive the correct data?

Checks:

- File type
- Structure
- Source verification
- Required business elements

Outputs:

- Intake Assessment

---

## Gate 2: Business Coverage Assessment

Question:

> Does the data support the business use case?

Checks:

- Required business elements
- Coverage against product requirements

Outputs:

- Coverage Assessment

---

## Gate 3: Data Quality Assessment

Question:

> Can we trust the data?

Checks:

- Coverage
- Validity
- Usability

Outputs:

- Data Quality Report
- Issue Register

---

## Gate 4: Mapping & Transformation Assessment

Question:

> Can the data be transformed into our canonical model?

Checks:

- Source mapping
- Transformation requirements
- Normalization requirements

Outputs:

- Mapping Specification
- Transformation Plan

---

## Gate 5: Implementation Readiness

Question:

> Should Engineering proceed?

Possible Outcomes:

- Ready
- Ready With Conditions
- Not Ready

Outputs:

- OEM Readiness Summary

---

# Documentation Philosophy

DO:

✅ Use tables

✅ Use scorecards

✅ Use issue registers

✅ Use mapping matrices

✅ Generate reports from YAML

---

DO NOT:

❌ Create 20-30 page analysis documents

❌ Create lengthy narrative reports

❌ Create manual data dictionaries

❌ Duplicate business rules across documents

---

# Canonical Business Elements

These elements represent the business requirements.

All OEMs must ultimately resolve into these elements.

| Field               | Target Coverage % | Minimum Coverage % |
| ------------------- | ----------------: | -----------------: |
| Part Number         |               100 |                100 |
| Model Year          |               100 |                100 |
| Model Name          |               100 |                100 |
| Trim Level          |               100 |                100 |
| Part Description EN |               100 |                100 |
| Part Description FR |               100 |                100 |
| MSRP                |               100 |                100 |
| Labour Hours        |               100 |                100 |
| Labour Rate         |               100 |                100 |
| Comments EN         |                40 |                 40 |
| Comments FR         |                40 |                 40 |

---

# Important Business Rules

## Descriptions

OEMs are expected to provide:

### Part Description EN

Dedicated English description field.

---

### Part Description FR

Dedicated French description field.

No transformation should be required.

---

## Comments

Comments are expected but not always fully populated.

Coverage expectation:

```yaml
target_pct: 40
minimum_pct: 40
```

---

# Canonical Record Types

A key discovery during framework design.

Analysis cannot begin until record type is identified.

---

## Atomic Record

Definition:

One row = one fitment.

Example:

| Part Number | Model Year | Model Name | Trim |
| ----------- | ---------- | ---------- | ---- |
| ABC123      | 2025       | Civic      | EX   |

Characteristics:

- Already normalized.
- No expansion required.

Configuration:

```yaml
input_pattern: atomic
```

---

## Aggregated Record

Definition:

One row represents multiple fitments.

Example:

| Part Number | Model | Year Range | Trim1 | Trim2 |
| ----------- | ----- | ---------- | ----- | ----- |
| ABC123      | Civic | 2020-2025  | EX    | LX    |

Characteristics:

- Requires normalization.
- Requires record explosion.

Configuration:

```yaml
input_pattern: aggregated
```

---

# Identified Transformation Patterns

## expand_year_ranges

Input:

```text
2020-2022
```

Output:

```text
2020
2021
2022
```

---

## expand_trim_columns

Input:

```text
Trim1
Trim2
Trim3
```

Output:

```text
Multiple normalized trim records
```

---

## normalize_currency

Input:

```text
$199.99
```

Output:

```text
199.99
```

---

## normalize_numeric

Input:

```text
"2.5"
```

Output:

```text
2.5
```

---

## generate_atomic_fitments

Purpose:

Convert aggregated structures into normalized fitment records.

---

# YAML Design Decisions

## Original Field-Centric Design

Example:

```yaml
field:
  description:
  validation:
  processing:
```

Problems:

- Repetitive
- Hard to maintain
- Business rules mixed with implementation rules

---

## Refactored Workflow-Centric Design

Structure:

```yaml
schema:

defaults:

canonical_model:

business_elements:

input_patterns:

quality_checks:

transformation_patterns:

assessment_workflow:

recommendation_rules:
```

Benefits:

- More maintainable
- Easier automation
- Easier onboarding
- Easier extension

---

# Complete YAML Structure

## schema

Framework metadata.

```yaml
schema:
  name:
  version:
  entity:
```

---

## defaults

Reusable definitions.

Example:

```yaml
coverage_profiles:

  mandatory:
    target_pct: 100
    minimum_pct: 100

  comments:
    target_pct: 40
    minimum_pct: 40
```

Purpose:

Avoid duplicating coverage rules.

---

## canonical_model

Defines target state after normalization.

Example:

```yaml
canonical_model:

  grain: accessory_fitment

  uniqueness_key:

    - part_number
    - model_year
    - model_name
    - trim_level
```

---

## business_elements

Business requirements.

Example:

```yaml
business_elements:

  model_year:

    coverage_profile: mandatory
```

Contains:

- Definitions
- Aliases
- Output fields
- Coverage expectations

Not transformations.

Not processing logic.

---

## input_patterns

Supported OEM structures.

```yaml
input_patterns:

  atomic:

  aggregated:
```

Purpose:

Determine normalization path.

---

## quality_checks

Reusable quality rules.

Examples:

```yaml
required_field_exists

coverage_threshold

valid_year

numeric_value

non_empty_text
```

---

## transformation_patterns

Reusable transformations.

Examples:

```yaml
expand_year_ranges

expand_trim_columns

normalize_currency

normalize_numeric

generate_atomic_fitments
```

---

## assessment_workflow

Framework execution order.

```yaml
identify_input_pattern

map_source_columns

identify_business_elements

validate_required_elements

calculate_field_coverage

execute_quality_checks

identify_required_transformations

normalize_to_canonical_model

build_issue_register

generate_recommendation
```

---

## recommendation_rules

Determines readiness outcome.

Possible values:

```yaml
ready

ready_with_conditions

not_ready
```

---

# Framework Outputs

## 1. Intake Assessment

Example:

| Item                   | Value      |
| ---------------------- | ---------- |
| File Type              | CSV        |
| Input Pattern          | Aggregated |
| Normalization Required | Yes        |

---

## 2. Coverage Assessment

| Field       | Coverage % | Status  |
| ----------- | ---------: | ------- |
| Part Number |        100 | Pass    |
| MSRP        |         98 | Warning |
| Comments EN |         45 | Pass    |

---

## 3. Mapping Assessment

| Source Field  | Canonical Field |
| ------------- | --------------- |
| Vehicle Year  | model_year      |
| Vehicle Grade | trim_level      |

---

## 4. Transformation Plan

| Transformation      | Required |
| ------------------- | -------- |
| expand_year_ranges  | Yes      |
| expand_trim_columns | Yes      |

---

## 5. Issue Register

| ID     | Severity | Description                    |
| ------ | -------- | ------------------------------ |
| DQ-001 | High     | MSRP missing for 2% of records |

---

## 6. OEM Readiness Summary

Status:

```text
Ready
Ready With Conditions
Not Ready
```

---

# Current Project Status

## Completed

✅ Five-Gate Framework

✅ Canonical Model Definition

✅ Canonical Business Elements

✅ Coverage Strategy

✅ Input Pattern Design

✅ Transformation Pattern Design

✅ Recommendation Framework

✅ Workflow-Centric YAML Architecture

---

## Not Yet Started

❌ Pilot Validation

❌ Historical OEM Testing

❌ Automation Engine

❌ Report Generator

❌ OEM-Specific Mapping Libraries

❌ Production Deployment

---

# Next Recommended Work Item

## Validate The Framework Against Real OEM Data

Do NOT continue expanding the framework yet.

The next activity should be:

### Step 1

Select 3-5 previous OEM onboarding files.

Recommended:

- Easy OEM
- Standard OEM
- Complex OEM
- Worst-case OEM

---

### Step 2

Run the framework manually.

For each OEM:

1. Identify input pattern.
2. Map source fields.
3. Assess business coverage.
4. Assess data quality.
5. Determine transformations.
6. Generate readiness recommendation.

---

### Step 3

Create Framework Gap Report.

Example:

| Gap                    | Severity | Required Change            |
| ---------------------- | -------- | -------------------------- |
| New year format found  | Medium   | Add transformation pattern |
| Ambiguous trim mapping | High     | Improve mapping logic      |

---

## Success Criteria

The framework is successful when an analyst can:

1. Receive a new OEM file.
2. Determine the input pattern in under 5 minutes.
3. Map all business elements.
4. Produce a recommendation.
5. Hand off to Engineering without further data discovery.

At that point the framework can be frozen as Version 1.0 and automation can begin.





# ============================================================================

# OEM ACCESSORIES CANONICAL SPECIFICATION

# VERSION 1.0 (DRAFT)

# PURPOSE:

# Single source of truth for OEM onboarding assessments.

# DRIVES:

# - Business Coverage Assessment

# - Data Quality Assessment

# - Mapping Assessment

# - Transformation Planning

# - OEM Readiness Recommendation

# ENTITY:

# OEM Accessory Fitments

# ============================================================================

schema:

  name: OEM Accessories Canonical Specification
  version: 1.0
  entity: accessory_fitment

# ============================================================================

# DEFAULTS

# Reusable configuration profiles.

# ============================================================================

defaults:

  coverage_profiles:

    mandatory:
      target_pct: 100
      minimum_pct: 100

    comments:
      target_pct: 40
      minimum_pct: 40

  statuses:

    pass:
      description: Meets all minimum requirements

    warning:
      description: Meets minimum requirements but below target

    fail:
      description: Does not meet minimum requirements

# ============================================================================

# CANONICAL MODEL

# Defines the desired state after normalization.

# ============================================================================

canonical_model:

  grain: accessory_fitment

  description: >
    One record represents one accessory applied
    to one model year and one trim.

  uniqueness_key:

    - part_number
    - model_year
    - model_name
    - trim_level

  required_output_fields:

    - part_number
    - model_year
    - model_name
    - trim_level
    - part_description_en
    - part_description_fr
    - msrp
    - labour_hours
    - labour_rate
    - comments_en
    - comments_fr

# ============================================================================

# BUSINESS ELEMENT GROUPS

# Groups used for reporting, scorecards and future expansion.

# ============================================================================

business_element_groups:

  fitment:

    description: Vehicle fitment information

    fields:
      - model_year
      - model_name
      - trim_level

  accessory:

    description: Accessory identification

    fields:
      - part_number
      - part_description_en
      - part_description_fr

  pricing:

    description: Pricing and installation information

    fields:
      - msrp
      - labour_hours
      - labour_rate

  comments:

    description: Installation notes and comments

    fields:
      - comments_en
      - comments_fr

# ============================================================================

# BUSINESS ELEMENTS

# Defines expected business data.

# No transformation logic belongs here.

# ============================================================================

business_elements:

  part_number:

    label: Part Number

    description: >
      Unique identifier assigned to an accessory.

    coverage_profile: mandatory

    aliases:
      - part_number
      - accessory_number
      - accessory_id
      - sku

    output_field: part_number

    quality_checks:
      - required_field_exists
      - coverage_threshold
      - non_empty_text

  model_year:

    label: Model Year

    description: >
      Vehicle model year associated with the accessory.

    coverage_profile: mandatory

    aliases:
      - model_year
      - year
      - vehicle_year

    accepted_representations:
      - single_year
      - year_range
      - year_from_year_to

    output_field: model_year

    quality_checks:
      - required_field_exists
      - coverage_threshold
      - valid_year

  model_name:

    label: Model Name

    description: >
      Vehicle model associated with the accessory.

    coverage_profile: mandatory

    aliases:
      - model
      - model_name
      - vehicle_model

    output_field: model_name

    quality_checks:
      - required_field_exists
      - coverage_threshold
      - non_empty_text

  trim_level:

    label: Trim Level

    description: >
      Vehicle trim associated with the accessory.

    coverage_profile: mandatory

    aliases:
      - trim
      - trim_level
      - vehicle_trim
      - package
      - grade

    accepted_representations:
      - single_trim_column
      - multiple_trim_columns

    output_field: trim_level

    quality_checks:
      - required_field_exists
      - coverage_threshold
      - non_empty_text

  part_description_en:

    label: Part Description EN

    description: >
      English accessory description.

    coverage_profile: mandatory

    aliases:
      - part_description_en
      - description_en
      - english_description

    output_field: part_description_en

    quality_checks:
      - required_field_exists
      - coverage_threshold
      - non_empty_text

  part_description_fr:

    label: Part Description FR

    description: >
      French accessory description.

    coverage_profile: mandatory

    aliases:
      - part_description_fr
      - description_fr
      - french_description

    output_field: part_description_fr

    quality_checks:
      - required_field_exists
      - coverage_threshold
      - non_empty_text

  msrp:

    label: MSRP

    description: >
      Manufacturer Suggested Retail Price.

    coverage_profile: mandatory

    aliases:
      - msrp
      - retail_price
      - list_price

    output_field: msrp

    quality_checks:
      - required_field_exists
      - coverage_threshold
      - numeric_value

  labour_hours:

    label: Labour Hours

    description: >
      Estimated installation labour hours.

    coverage_profile: mandatory

    aliases:
      - labour_hours
      - labor_hours
      - install_hours

    output_field: labour_hours

    quality_checks:
      - required_field_exists
      - coverage_threshold
      - numeric_value

  labour_rate:

    label: Labour Rate

    description: >
      Installation labour rate.

    coverage_profile: mandatory

    aliases:
      - labour_rate
      - labor_rate

    output_field: labour_rate

    quality_checks:
      - required_field_exists
      - coverage_threshold
      - numeric_value

  comments_en:

    label: Comments EN

    description: >
      English installation notes.

    coverage_profile: comments

    aliases:
      - comments_en
      - notes_en
      - installation_notes_en

    output_field: comments_en

    quality_checks:
      - coverage_threshold

  comments_fr:

    label: Comments FR

    description: >
      French installation notes.

    coverage_profile: comments

    aliases:
      - comments_fr
      - notes_fr
      - installation_notes_fr

    output_field: comments_fr

    quality_checks:
      - coverage_threshold

# ============================================================================

# INPUT PATTERNS

# Defines supported data structures from OEMs.

# Determines normalization behaviour.

# ============================================================================

input_patterns:

  atomic:

    description: >
      One row represents one fitment.

    normalization_required: false

    example:

      part_number: ABC123
      model_year: 2025
      model_name: Civic
      trim_level: EX

  aggregated:

    description: >
      One row represents multiple fitments and must
      be expanded before assessment.

    normalization_required: true

    common_patterns:
      - year_range
      - multiple_trim_columns

    example:

      part_number: ABC123
      model_name: Civic
      year_range: 2020-2025

      trim_1: EX
      trim_2: LX
      trim_3: Sport

    transformation_patterns:

      - expand_year_ranges
      - expand_trim_columns
      - generate_atomic_fitments

# ============================================================================

# QUALITY CHECK LIBRARY

# Reusable validation checks.

# ============================================================================

quality_checks:

  required_field_exists:

    description: >
      Business element can be located in the source file.

  coverage_threshold:

    description: >
      Population percentage meets the configured coverage profile.

  valid_year:

    description: >
      Value can be interpreted as a valid model year.

    examples:

      valid:
        - 2025
        - 2018
        - 2030

      invalid:
        - Current
        - Future
        - TBD

  numeric_value:

    description: >
      Value can be converted to numeric format.

  non_empty_text:

    description: >
      Field contains meaningful text.

# ============================================================================

# TRANSFORMATION PATTERN LIBRARY

# Reusable normalization rules.

# ============================================================================

transformation_patterns:

  expand_year_ranges:

    description: >
      Converts year ranges into individual years.

    examples:

      input: 2020-2022

      output:
        - 2020
        - 2021
        - 2022

  expand_trim_columns:

    description: >
      Converts multiple trim columns into normalized records.

    examples:

      input:
        trim_1: EX
        trim_2: LX
        trim_3: Sport

  normalize_currency:

    description: >
      Removes currency symbols and formatting.

    examples:

      input: "$199.99"
      output: 199.99

  normalize_numeric:

    description: >
      Converts numeric text values into numeric format.

    examples:

      input: "2.5"
      output: 2.5

  generate_atomic_fitments:

    description: >
      Produces canonical fitment records from aggregated
      source structures.

# ============================================================================

# MAPPING CONFIDENCE MODEL

# Used during analyst review.

# ============================================================================

mapping_confidence:

  high:
    description: Direct semantic match.

    examples:
      - model_year -> Model Year
      - part_number -> Part Number

  medium:
    description: Reasonable interpretation required.

    examples:
      - package -> Trim Level
      - grade -> Trim Level

  low:
    description: Ambiguous mapping requiring investigation.

# ============================================================================

# ASSESSMENT WORKFLOW

# Defines the onboarding assessment sequence.

# ============================================================================

assessment_workflow:

- identify_input_pattern
- map_source_columns
- identify_business_elements
- validate_required_elements
- calculate_field_coverage
- execute_quality_checks
- identify_required_transformations
- normalize_to_canonical_model
- build_issue_register
- generate_recommendation

# ============================================================================

# RECOMMENDATION RULES

# Determines onboarding outcome.

# ============================================================================

recommendation_rules:

  ready:

    description: >
      Engineering can proceed.

    conditions:

      - all_business_elements_mapped

      - all_mandatory_coverage_profiles_pass

      - no_unresolvable_transformation_requirements

  ready_with_conditions:

    description: >
      Engineering can proceed with documented mitigations.

    conditions:

      - all_business_elements_mapped

      - transformable_quality_issues_exist

      - transformation_plan_defined

  not_ready:

    description: >
      Integration should not proceed until issues are resolved.

    conditions:

      - missing_business_element

      - coverage_below_minimum

      - unmappable_business_element

      - unsupported_file_structure

# ============================================================================

# GENERATED DELIVERABLES

# All assessment outputs should derive from this specification.

# ============================================================================

deliverables:

- intake_assessment
- business_coverage_assessment
- mapping_assessment
- transformation_plan
- issue_register
- oem_readiness_summary
