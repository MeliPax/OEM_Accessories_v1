# 05 — Metadata Capture

**Status:** Draft, for review
**Updated:** 2026-12-24
**Links:** [architecture](01_ARCHITECTURE.md) · [decisions](04_DECISIONS.md) · [data dictionary](../semantics/06_DATA_DICTIONARY.md) · [code lists](../semantics/08_CODE_LISTS.md)
**Summary:** Every batch, run, layer and row carries metadata that answers four questions: what arrived, what happened to it, where each value came from, and whether it can be trusted. Metadata is declared in config (`metadata.yaml` plus one contract per table) and written by the engine, never by steps. A write that can't fill a required field fails. This page says what is captured and why. Every column is defined in the [data dictionary](../semantics/06_DATA_DICTIONARY.md) only.

## 1. Principles

1. **The engine captures metadata, steps don't.** Steps transform data. The engine wraps every step, read and write, and records what happened. A new OEM gets full metadata without writing any metadata code.
2. **Declared in config, enforced at write.** `metadata.yaml` says which audit columns each layer carries and which ops records each run writes. Each table has a contract. A write missing a required field fails.
3. **Rows say where they came from. The run says how they were made.** A row carries its run ID and its source reference (file, sheet, row, or pull and record). The versions used (template, layout, recipe, vocabulary, contracts, code) are recorded once, on the run, as content hashes and the git SHA. Nothing is hand-numbered (V3-D31).
4. **Every run can be reproduced.** The same bronze plus the same run config gives the same silver and gold.
5. **Metadata is small and kept.** The `ops` tables are tiny next to the data, and bronze retention doesn't delete them.

## 2. What is captured, and where

| Kind | Answers | Captured as | Defined in |
|---|---|---|---|
| Identifiers | Which delivery, file, pull, run, publish, source row, SKU? | IDs | [dictionary §1](../semantics/06_DATA_DICTIONARY.md#1-identifiers) |
| File registry | What arrived, from whom, is it a duplicate, which template, does the content match the upload? | file manager DB, at upload | [§2](../semantics/06_DATA_DICTIONARY.md#2-file-registry) |
| Capture | What went into bronze, how big, what went wrong | bronze columns, `ops.run.capture` | [§3](../semantics/06_DATA_DICTIONARY.md#3-bronze), [§10.1](../semantics/06_DATA_DICTIONARY.md#101-opsrun-one-row-per-run) |
| Row lineage | Where did this row come from? | audit columns | [§8](../semantics/06_DATA_DICTIONARY.md#8-audit-columns) |
| Column lineage | Which OEM header became this column? | `ops.header_map` | [§10.5](../semantics/06_DATA_DICTIONARY.md#105-opsheader_map-one-row-per-canonical-column-per-sheet) |
| Operations | What ran, with which config, how long, how many rows? | `ops.run`, `ops.step` | [§10.1–10.2](../semantics/06_DATA_DICTIONARY.md#10-ops-tables) |
| Quality | Which rules fired, what was rejected, what drifted? | `ops.issue`, `ops.quarantine`, `_dq_flags` | [§10.3–10.4](../semantics/06_DATA_DICTIONARY.md#103-opsissue-one-row-per-finding) |
| Publish | What changed for the API, did the checks pass, is it visible? | `ops.publish`, history tables | [§7](../semantics/06_DATA_DICTIONARY.md#7-gold), [§10.6](../semantics/06_DATA_DICTIONARY.md#106-opspublish-one-row-per-batch-table--oem--model) |
| Decisions | What is waiting for a person, what did they decide? | `ops.review_queue` | [§9](../semantics/06_DATA_DICTIONARY.md#9-review-queue-opsreview_queue) |
| Definitions | What does each column mean? | contracts, glossary | [contracts](#3-definitions-contracts), [glossary](../semantics/01_GLOSSARY.md) |

**Checks the metadata makes possible:**
- **Reconciliation:** every source row the reader produced ends in silver, in quarantine, or dropped with a reason. A row left over fails the run.
- **Grain:** no duplicate keys in gold.
- **Delivery comparison:** each batch is compared with its unit's previous valid batch: parts added, prices and labour changed, columns moved, for information. What is missing from a delivery is not checked (V3-D43). Changes beyond the thresholds in `metadata.yaml` raise an issue.
- **Profiles:** null rate, distinct count and pattern conformity per silver column, against the previous delivery. These are computed when the run report is built. Example: MSRP null rate jumping from 0% to 40% means a column moved.

## 3. Definitions: contracts

Each silver and gold table has a contract in `v3/contracts/<layer>/<table>.yaml`. It is the machine-readable form of that table's section of the data dictionary, and once contracts exist the dictionary is generated from them (V3-D34). The engine validates writes against it, and the API documentation is built from it:

```yaml
table: gold.accessory_fitment
version: 1                          # semver; a breaking change is announced to the API
owner: accessories-data
key: [oem, part_number, vehicle_key]
freshness: { expected_every: 31d }  # per-OEM override possible
columns:
  part_number:  { term: ACC-02, type: string, nullable: false }
  vehicle_key:  { term: VEH-16, type: string, nullable: false }
  msrp:         { term: PRC-01, type: decimal(10,2), nullable: true }
  dealer_net:   { term: PRC-02, type: decimal(10,2), nullable: true, sensitivity: int }
audit: gold                         # adds the gold audit columns from metadata.yaml
history: append_batches            # append-only; ops.publish marks the valid batch per OEM
```

- `term` links each column to its glossary definition. The meaning is written only there.
- `sensitivity` ([CL-13](../semantics/08_CODE_LISTS.md#cl-13-sensitivity)) is carried to the API, so the API knows which fields need permissions.
- `freshness` raises an alert when an OEM hasn't delivered within the expected interval.

## 4. Configuration: `metadata.yaml`

One global file declares what is captured. The engine reads it at start:

```yaml
audit_columns:
  bronze: [_run_id, _loaded_at]
  silver: [_run_id, _loaded_at, _source_key, _dq_flags]
  silver_accessory_extra: [_file_id, _sheet, _source_row, _seq]
  silver_vehicle_extra:   [_pull_id, _source_record]
  gold:   [_run_id, _loaded_at, _publish_id, _source_keys]
ops_tables: [run, step, issue, quarantine, header_map, publish, watermark, review_queue]
drift_thresholds:                  # against the unit's previous valid batch
  row_count_change_pct: 25
  null_rate_change_pct: 20
retention:
  ops: keep
  quarantine: 2y
  history: keep
  bronze: V3-Q09                   # open question
lineage:
  openlineage: false               # optional: also emit OpenLineage events for an external catalogue
```

Per-OEM additions go in the OEM config, for example a different `freshness` or extra drift thresholds. They can add to the global rules, never remove a required field.

## 5. What the metadata gives you

### 5.1 Tracing one value

```
API: part 08P17-30A-110 on SKU (Honda, 2026, FL2H9VEN)
  └─ gold.accessory_fitment     _publish_id G-ACC-HONDA-20261223-01, _source_keys [k1]
      └─ silver.accessory_fitment   _source_key k1, _run_id R-20261223-0001
          ├─ ops.run               config hashes: layout honda_2026 a91f…, vocabulary 3c07…
          ├─ ops.header_map        part_number ← "Part Number / Kit Part Number" (col B, alias)
          └─ bronze.raw_sheet       file F-0412, sheet 26MY_ACCORD_DATA, row 15
              └─ landing            Accord.xlsm, received 2026-05-04, sha256 …, batch B-2026-05-04-HONDA
```

### 5.2 Run report

Built from the `ops` tables at the end of every run. Sections:
- files and sheets captured;
- row reconciliation per layer;
- quarantine by reason;
- issues (DQ, drift, capture);
- delivery comparison;
- match summary;
- review items opened;
- publish result.
