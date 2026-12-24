# 06 — Design Review

**Status:** Partly decided (section 5)
**Updated:** 2026-12-24
**Links:** [architecture](01_ARCHITECTURE.md) · [metadata](05_METADATA.md) · [decisions](04_DECISIONS.md) · [ontology](../semantics/02_ONTOLOGY.md)
**Summary:** The direction is right. The design has three problems that will break it as written: the vehicle key, the meaning of "ambiguous", and collisions in gold. It is also built for more scale and change than the data has. A full delivery from every OEM is about 20 MB, and there are seven templates. Rebuilding silver and gold in full on every run, and keeping versions and metadata on the run instead of on every row, removes most of the moving parts. Each item below is a proposal. None of it is applied to 01–05 until it is accepted.

## 1. What will break

### R1. A model number does not identify one vehicle

ONT-01 and VEH-07 say a model number is unique within (make, model year), and they are marked Confirmed. The gold catalogue merge uses that as its key. The current vehicle DB (`accy_v2/model_lookup/db/db_vehicle_models.csv`, 12,603 rows, checked 2026-12-24) contradicts this:

| Finding | Count | Example |
|---|---|---|
| (make, year, model number) keys that occur more than once | 3,046 of 7,521 (40%) | |
| …of which with different Chrome styles | 968 | Mitsubishi 2019 `CE45-G`: Eclipse Cross SE, SE w/Tech Package, SE Black Edition. BMW 2024 `53DP`: X3 xDrive30i, with and without M Sport |
| The same vehicle stored twice, in two formats | most of the rest | Honda 2024 `3B4H2RE`: `EX AWD` with trim and style ID, and `PROLOGUE, EX` with neither |
| Exact duplicate rows | 878 | Kia 2019 `A8S42GA1FEV1DD014` twice |

Packages share a model number. So the configuration is the Chrome **style**, and the model number is an attribute of it: many styles to one model number.

**Fix:**
- `gold.vehicle_catalogue`: one row per style, keyed by (make, model year, `style_id`), with `model_number` as a column.
- Internal DB rows have no style. They join to Chrome on (make, model year, model number) and are provisional only when no Chrome style has that number.
- `gold.accessory_fitment` stays part × model number × year. Styles that share a number collapse to one row.
- Correct ONT-01, VEH-07 and the related rules. Exact duplicates are dropped at silver with an `info` count.

### R2. "Ambiguous" treats the normal case as an error

01 §5, BR-MAT-03 and CL-06 say: several configurations, and the attributes can't narrow them → ambiguous → review queue. But an accessory fitting several configurations is the normal case. "Fits every 2026 Palisade" is one statement that becomes about 20 model numbers. As written, most fitment would go to review.

**Fix:** define the match as a *partial specification*:
- A vehicle matches a statement when every attribute the statement gives equals the vehicle's value. Attributes the statement doesn't give don't constrain the match.
- Outcomes are `matched` (one or more vehicles) and `unmatched` (none).
- The only real ambiguity happens before the join, when a token isn't recognized: `Calligraphy Night` with `Night` unknown. That outcome is `unresolved` (unknown token) and goes to review, with the token.

This is still a plain join: one row per stated attribute, compared on equality.

### R3. Nothing says what happens when two rows land on the same gold key

Two silver rows can produce the same part × model number × year. This happens when a part is listed under `Calligraphy` and under `Calligraphy Hybrid`, on two sheets, or in two files of one delivery. The two rows may differ in price, labour hours or comment. No rule covers this.

**Fix:** add BR-MAT-07:
- Rows with the same values merge into one.
- Rows with different values block that OEM's publish and list the conflicting rows.
- An OEM may have a configured tie-break, for example "latest file wins". When it applies, it is logged.

**Same problem in silver:** silver's business key is (oem, part, model, year, trim) without the attributes. So a `Calligraphy` gas row and a `Calligraphy` hybrid row fail as duplicates. Silver shouldn't enforce a business key at all. Its grain is "one source row × one exploded statement", keyed by `_source_key` plus a sequence number. Uniqueness is checked once, in gold.

### R4. The reconciliation check can't fail

05 §5.3 checks `rows_in × explode_factor = rows_out + rows_quarantined`. The explode factor differs per row, and it is computed from `rows_out`, so the equation always holds.

**Fix:** check that every source row is accounted for. Each `_source_key` the reader produced must end in one of three places:
- one or more silver rows;
- quarantine;
- dropped with a reason, for example a blank, footer or title row.

That is one anti-join. Any key left over fails the run (ONT-08).

### R5. Fuzzy header matching can pick the wrong column without anyone noticing

Several headers sit close to each other: `Price` and `List Price`, `Dealer Net` and `Dealer Net Total`. `Suggested Base Retail Price` means different things at Hyundai and Kia. A fuzzy match that maps a column on its own can put dealer cost into `msrp`, and nothing fails.

**Fix (standard practice):**
- Headers resolve by **exact match on a normalized alias list per OEM** (casefold, collapsed spaces, punctuation stripped).
- Fuzzy matching only **suggests**: the drift report shows "`Dealer  Nett` looks like `dealer_net` (0.93)". A person adds the alias.
- A missing required column blocks that file.

Header resolution is then deterministic, which fits the precise keywords you want.

### R6. The API may serve stale data after a publish

Delta tables in a Lakehouse are read through the SQL analytics endpoint. That endpoint syncs its metadata from Delta with a delay. An API reading through it can see the old version, or a mix of old and new, right after a publish. That defeats write-audit-publish. "Swap staging in atomically" is also not something a Lakehouse can do across tables.

**Fix:** decide V3-Q03 now, not late.
- Serve gold from a transactional database: Fabric SQL Database or Azure SQL, with indexed lookups by model number.
- Publish = checks pass on the staged data, then one transaction replaces that OEM's rows.

If gold stays in Delta, the API reads Delta directly, not through the endpoint. Verify the sync delay on your capacity before relying on either option.

### R7. One OEM can block every OEM, and two runs can collide

- **Publish per OEM.** Gold is replaced per OEM: only that OEM's rows, in one transaction. A blocked Kia check then doesn't hold back a Honda update.
- **One run per OEM at a time.** A lock row in `ops.run`, or orchestrator concurrency set to 1. Without it, two uploads close together race on gold.

### R8. Incremental Chrome pulls miss corrections to past years

A watermark of "last pulled" never looks at a past year again. Chrome corrects and adds styles after launch.

**Fix:** every run re-pulls a fixed window per make, for example model years current − 2 to current + 1. Unchanged responses are skipped by hash. This needs no change feed and closes V3-Q02. `ops.watermark` shrinks to the last hash per (source, make, year).

### R9. V3-Q01 blocks the build

Whether a delivery is a full snapshot or an addition decides three things:
- what "removed" means;
- whether gold is replaced or merged;
- what `supersedes_file_id` points to.

Honda sends one file per model, so the likely answer is **snapshot per file scope**: a new file for (OEM, model, year) replaces the previous file for that scope. This needs your answer before the engine is built.

## 2. What to simplify

### S1. Rebuild silver and gold in full on every run

The data is small: about 20 MB of JSON for every OEM, and a fraction of a second per sheet to read. Make only capture incremental:
- each run reads the **current bronze set**: the latest non-superseded file per scope (R9) plus the latest pull per (make, year);
- it rebuilds silver and gold from that set.

What this removes:
- replays, and the vocabulary-change runbook: a vocabulary change takes effect on the next run;
- the `_vocab_version` matching rule: both sides always use the same version;
- downstream "unchanged pull" skipping;
- every incremental merge path.

It also makes runs idempotent: the same bronze and the same config give the same output.

### S2. Find values by their label, not by position with a fallback

"Position first, then keyword scan" needs a check that the position holds the right value, and that check is a label check anyway. Use one mechanism:
- find the label (`Model Name`) inside a scan window and read the cell to its right;
- find the header row by its required keywords.

Positions are kept only for values with no label. Drift is then "the label moved since the last delivery", taken from `ops`. Configs get shorter, and an inserted row no longer causes a fallback.

```yaml
context:
  model:      { right_of: "Model Name", scan_rows: 10 }
  model_year: { right_of: "Model Year", scan_rows: 10 }
header: { row_containing: ["Part Number", "Dealer Net"], scan_rows: 20 }
```

### S3. Keep versions on the run, not on every row

Silver has 13 audit columns. Most of them repeat what the run already knows: template, layout, recipe, vocabulary version, capture version and reader library. Standard practice is that a row points to its run, and the run records the versions.

| Keep on rows | Drop (where it lives instead) |
|---|---|
| `_run_id`, `_source_key` (file, sheet, row, or pull + record), `_loaded_at`; gold adds `_publish_id` | `_template`, `_layout_version`, `_recipe_version`, `_vocab_version`, `_capture_version`, `_reader_lib` (on `ops.run`); `_business_key`, `_record_hash` (computed from the contract when needed); `_exploded_from` (`_source_key` already names the origin) |

Write versions as content hashes plus the git SHA, recorded by the engine. Hand-typed `version: 12` lines in vocabulary and recipe files will be forgotten. Contracts keep a human semver, because a breaking change has to be announced.

### S4. Seven ops tables instead of thirteen

| Keep | Absorbs |
|---|---|
| `ops.run` | `config_snapshot` (resolved config as JSON, git SHA), `capture` totals |
| `ops.step` | `step_metric` |
| `ops.issue` | `dq_result`, `layout_drift`, capture warnings, profile drift. One table with a `kind` column |
| `ops.quarantine` | |
| `ops.header_map` | |
| `ops.publish` | `match_summary`, delivery comparison (JSON) |
| `ops.watermark` | last hash per (source, make, year) |

`column_profile` and `dataset_version` are computed when the run report is built. Silver is small enough to profile on the spot.

### S5. Keep gold history as snapshots, not SCD2

SCD2 on gold adds `valid_from`, `valid_to`, `_is_current`, `_change_type`, `_first_seen_batch` and `_last_seen_batch` to every served row, plus merge logic to maintain them. Instead:
- gold tables hold the **current** state only;
- each publish appends a copy to `gold.<table>_history`, partitioned by `publish_id`. A few hundred thousand rows a month is small.

"What did the API serve on date X" becomes one filter, and `_change_type` becomes a diff between two publishes, computed for the run report.

The labour rate ledger keeps `effective_from` / `effective_to`, because those are business dates, not technical history.

### S6. Version the API, not the views too

Versioned gold views (`gold.v1_*`) and a versioned API version the same thing twice. The API owns the versions. Gold has one current contract. On a breaking change, the API keeps serving the old shape from the new table until consumers have moved.

### S7. Make steps plain functions

- A step is `df → df`. To reject a row, it sets a `_reject_reason` column.
- The engine splits rejected rows into quarantine, and counts rows before and after for the metrics. No `StepResult` type is needed.
- **One dataframe library: Polars.** DuckDB is only a local query tool, not part of the pipeline. Two engines double what has to be tested.

### S8. One entry point

Use `run(oem)`, which captures new files, rebuilds silver, matches and publishes. The labour rate remains its own recipe and ledger, and `run(oem, only="labour_rate")` still runs it alone. One entry point means less orchestration code and fewer run types.

### S9. Each fact in one document, and code next

- **Columns are listed in three places:** 01 §2, 05 §4–6 and semantics 06. They already disagree: bronze has `loaded_at` without the `_` prefix, and `source = internal` in 01 §4 against `internal_db` in CL-02. Make the contracts the single source. Generate 06 (data dictionary) and 08 (code lists) from the contract and code-list YAML once they exist. 01 and 05 link to them instead of repeating columns.
- **Docs ahead of code:** there are about 2,600 lines of design docs and no code yet. Build the engine plus the Kia pilot next. Many open questions (Q08, Q16–Q19, Q22) are answered faster by running real files than by writing more.

## 3. Keep as is

These match standard practice and are proportionate:
- the immutable landing zone with a file registry and hash duplicate check;
- bronze as one JSON row per sheet or pull;
- a shared vocabulary with conflict checks, golden examples and an unknown-token report;
- config validated by a schema (pydantic) at load, `safe_load`, quoted codes;
- the core free of Fabric code, and the local run as the test environment;
- quarantine with reason codes and flags raised once per key (VW);
- write-audit-publish (with R6 and R7);
- part numbers never padded;
- a row-by-row comparison against v2 before each OEM switches over.

## 4. Proposed changes to the decision log

| Change | Affects |
|---|---|
| Vehicle configuration = Chrome style. Model number is an attribute, many styles to one number | V3-D new, ONT-01, VEH-07, 03 §4, 06 §6.2 |
| Match = partial specification. Outcomes `matched` / `unmatched` / `unresolved` | 01 §5, BR-MAT-03, CL-06, CL-14 |
| Gold key collisions: identical rows merge, conflicting rows block, optional tie-break | BR-MAT-07 new |
| Silver has no business-key uniqueness. Gold does | 05 §8 contract example, 06 §3 |
| Reconciliation = every `_source_key` accounted for | 05 §5.3, ONT-08 |
| Header resolution exact on aliases. Fuzzy only suggests | V3-D07 revised |
| Gold served from a transactional DB, published per OEM in one transaction, one run per OEM | V3-Q03 closed, 01 §6 |
| Chrome re-pulls a fixed year window, skipped by hash | V3-Q02 closed, 01 §4 |
| Silver and gold rebuilt in full from the current bronze set | 01 §3–5, 02 §3, V3-D new |
| Label-anchored reader | V3-D08 revised, 01 §2.3 |
| Row audit = run ID, source key, load time (+ publish ID). Versions on the run | 05 §5–6, §9 |
| Seven ops tables | 05 §7, §9 |
| Gold current + snapshot per publish, no SCD2 | 05 §6, 01 §4, §6 |
| API owns versioning. No versioned views | 01 §6 |
| Steps `df → df` with `_reject_reason`. Polars only | 01 §7–8 |
| Contracts are the single source of columns. 06 and 08 generated later | V3-D26 note, 01, 05 |

## 5. Outcome (2026-12-24)

| Item | Outcome |
|---|---|
| R1 vehicle key | Accepted, refined: the key differs per OEM ([analysis](07_VEHICLE_IDENTITY_AND_FITMENT_ANALYSIS.md), V3-D36). Package option code and style ID kept apart (V3-D38) |
| R2 ambiguous | Part to vehicle relationships and the fitment rule defined (V3-D37). What a general trim means is set per OEM at onboarding (V3-D40) |
| R3 gold collisions | Set per OEM at onboarding: `duplicate_fitment` (V3-D40) |
| R4 reconciliation | Applied (01 §9, 05 §2) |
| R5 fuzzy headers | Accepted: V3-D07 revised |
| R6 SQL endpoint | API keeps the SQL endpoint. Publish waits until the endpoint shows it: V3-D35 |
| R7 OEM isolation | Accepted: V3-D28 |
| R8 Chrome corrections | Corrections allowed, applied only after approval: V3-D29. Re-pull cadence: V3-Q02 |
| R9 snapshot vs addition | Each ingestion is new data, batched per model (V3-D42). Missing parts out of scope (V3-D43) |
| S1 full rebuild | Silver accepted (V3-D30). Gold: append, check, promote batches instead (V3-D33) |
| S2 label-anchored reader | Accepted: V3-D08 revised |
| S3 versions on the run | Accepted: V3-D31 |
| S4 seven ops tables | Accepted: V3-D32 |
| S5 snapshots, no SCD2 | Replaced: every gold table is append-only, with a valid batch per OEM (V3-D33) |
| S6 API-only versioning, S7 plain steps, S8 one entry point | Not yet discussed |
| S9 one definition per column | Accepted: V3-D34 |
