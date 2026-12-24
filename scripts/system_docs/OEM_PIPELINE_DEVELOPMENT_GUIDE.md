# OEM Pipeline Development Guide (the VW model)

**Status:** Draft for review
**Updated:** 2026-11-24
**Reference implementation:** [`source_code/VW/`](../../source_code/VW/) (vehicle ingest + accessory pipelines, 78 flag codes, 304 passing tests)
**Applies to:** every new OEM pipeline built in this format (Kia is next), and to any existing OEM moved to it
**Summary:** what a pipeline must do, and how, so that it runs, explains itself and is maintained the same way for every OEM

---

## 0. How to use this guide

- **Section 1** shows the model in one picture.
- **Section 2** is the requirements list. Each requirement has an ID (`R3.2`), a level and the VW file that shows how it's done. Build to these.
  - **MUST:** a pipeline that skips it isn't in this format.
  - **SHOULD:** expected; skip only with a recorded reason.
- **Section 3** is the adoption checklist for a new OEM, in build order.
- **Section 4** says what to copy from VW and what is OEM-specific.
- **Section 5** is the definition of done.

The guide is about the **automation side**: how a run is configured, driven, logged, checked, stored, tested and tracked. It doesn't prescribe how an OEM's data is parsed. That differs per OEM and lives in its config and parse steps.

---

## 1. The model in one picture

```mermaid
flowchart LR
    subgraph SRC["Source files (datasets/)"]
        VX["Vehicle export<br/>(model numbers + free text)"]
        AX["Accessory catalogue<br/>(parts by model name + years)"]
    end
    CFG[("config/*.yaml<br/>vocabulary · availability · rules · messages")]
    subgraph P1["Pipeline 1: vehicle ingest<br/>run_ingest.py"]
        I1["config → ingest → staging → year window →<br/>clean → parse → resolve → validate → verify → write"]
    end
    subgraph P2["Pipeline 2: accessories<br/>run_accessories.py"]
        I2["config → ingest → staging → year window → part numbers →<br/>clean → resolve names → lookup → build dict →<br/>coverage → validate → verify → export"]
    end
    VX --> P1
    AX --> P2
    CFG --> P1
    CFG --> P2
    P1 -->|"db/final/vehicles_&lt;run_id&gt;.csv<br/>(newest is read)"| P2
    P1 --> R1["db/review/review_queue_&lt;run_id&gt;.csv"]
    P2 --> OUT["output/&lt;run_id&gt;.xlsx<br/>one sheet per model"]
    P2 --> R2["db/review/accessory_review_&lt;run_id&gt;.csv"]
    P1 & P2 --> LOG["db/logs: run log · changes · flags · steps<br/>db/dq: one summary row per run"]
```

Two pipelines, run in order, both driven by the same config and both writing the same kinds of evidence:

1. **Vehicle ingest** turns the OEM's vehicle export into a clean vehicle database with structured fields.
2. **Accessories** attaches model numbers to the accessory catalogue by **looking up** the vehicle database once per unique key, then exports one sheet per model.

Everything a person needs to act on goes into a **review file**, and every problem carries a **coded flag** with its causes and fix.

---

## 2. Requirements

### R1. Structure and entry points

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R1.1 | MUST | One self-contained folder per OEM: `source_code/<OEM>/` with `config/`, `pipeline/`, `tests/`, `datasets/`, `db/`, `output/`, `planning/`, plus `README.md`, `ARCHITECTURE.md`, `CHANGELOG.md`, `CLAUDE.md`, `requirements.txt` | `source_code/VW/` |
| R1.2 | MUST | One entry script per pipeline (`run_ingest.py`, `run_accessories.py`), runnable from the OEM folder with defaults from config. Options only override (`--source`, `--db-dir`, `--config-dir`, `--no-export`) | `run_accessories.py` |
| R1.3 | MUST | The pipeline logic is callable from a notebook as well as the command line, through the same function. The script is a thin wrapper | `build_accessory_model_dict()` |
| R1.4 | MUST | `pipeline/` holds **plain helper modules, one job each** (config, ingest, clean, parse, resolve, validate, lookup, verify, logging, messages, storage). No module mixes two jobs | `pipeline/*_helpers.py` |
| R1.5 | MUST | Defined exit codes: `0` = ok or ok with warnings, `1` = errors flagged or the run failed, `2` = main settings file unreadable | `run_accessories.py` docstring |
| R1.6 | MUST | The run ends with one summary line: status, key counts, and the path of every file written (export, review, lookup, verified, the input files used) | `run_accessories.py` `main()` |

### R2. Configuration drives behaviour

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R2.1 | MUST | **No model, word, year, rule, threshold, unit, column name or message is hard-coded.** A new vehicle, word or file layout is a config change, not a code change | `config/` |
| R2.2 | MUST | Config is split by kind, one file each:<br/>• `pipeline.yaml`: sources, year windows, logging<br/>• `categories.yaml`: taxonomy fields<br/>• `models.yaml`: models and aliases, shared by both pipelines<br/>• `keywords.yaml`: vocabulary<br/>• `vehicles/<model>.yaml`: availability per year<br/>• `accessories.yaml`: file layout, rules, export<br/>• `messages.yaml`: flag wording | README *Configuration* |
| R2.3 | MUST | **Config is validated before any data is read.** Every problem is collected (not just the first) and reported with a `CONFG_` code, the file, the entry and the fix. A broken config stops the run (fatal) | `config_helpers.py` `ConfigError`, `_raise_if` |
| R2.4 | MUST | Validation covers cross-file consistency, not just syntax. For example: a value in an availability file that no keyword produces, overlapping year ranges, an export column that doesn't exist, a header used twice | `validate_taxonomy`, `load_option_sets` |
| R2.5 | MUST | A **scaffold command** creates new per-model config from a template that shows every option. It fills the known fields and never overwrites a file. Files starting with `_` are never read | `new_vehicle.py`, `vehicles/_template.yaml` |
| R2.6 | MUST | Every per-model file carries a review status: `drafted` (built from data) or `reviewed`, with `reviewed_by` and `reviewed_on` | `vehicles/*.yaml` |
| R2.7 | SHOULD | A **config version hash** of the vocabulary and availability files is written on every output row. A later pipeline that finds a different hash warns that its input is stale and names the rerun | `taxonomy_version()`, `ACCESS_DB_STALE` |
| R2.8 | SHOULD | Config writes its definitions out as tables each run (`db/definitions/dim_<name>_<run_id>.csv`), so the rules a run used can be inspected without reading YAML | `export_definitions()` |

### R3. Run orchestration

```mermaid
sequenceDiagram
    participant E as Entry script
    participant C as Run context (start_run)
    participant S as run_step(ctx, name, func, df)
    participant L as Logs (run · steps · changes · flags)
    E->>C: start_run(settings, source, db_dir) → run_id, loggers, catalogue
    loop each step, in a fixed order
        E->>S: run_step(ctx, "clean", func, df, conditions, key_cols, watch_cols)
        S->>L: STEP START (rows in, conditions)
        S->>S: func(df)
        alt func raises
            S->>L: FATAL (code, reason) + step row status=failed
            S-->>E: re-raise → exit 1
        else ok
            S->>L: every changed value (before → after, rule)
            S->>L: STEP END (rows in/out/changed/excluded/flagged, duration)
        end
    end
    E->>C: end_run(status, summary) → one row in <pipeline>_runs.csv
```

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R3.1 | MUST | Each run creates a **run context** holding the run id, loggers, message catalogue, settings and the change/flag/exclusion lists. Every helper receives it | `logging_helpers.start_run()` |
| R3.2 | MUST | **Run id** = `<pipeline>_<YYYYMMDD_HHMMSS>` (e.g. `vw_accessories_20261029_085242`). Every file the run writes carries it | `start_run()` |
| R3.3 | MUST | **Every step goes through one wrapper**, `run_step(ctx, name, func, df, conditions, key_cols, watch_cols)`, which logs start, end, counts and duration. A step can't skip logging | `run_step()` |
| R3.4 | MUST | Steps run in a **fixed, documented order**, and the order is the same in the code, the README and the architecture doc | README diagram |
| R3.5 | MUST | **Run status** is derived from the flags, never set by hand:<br/>• `failed`: a fatal<br/>• `ok_with_errors`: errors flagged<br/>• `ok_with_warnings`: warnings flagged<br/>• `ok`: none | `run_status()` |
| R3.6 | MUST | **Fatal stops are explicit:** missing source file, broken config, output file locked (open in Excel), or a proof rate below its threshold. Each fatal has a code and goes through `fatal(ctx, code, ...)` | `fatal()`, `ACCESS_EXPORT_FILE_LOCKED` |
| R3.7 | MUST | A downstream pipeline reads the **newest** upstream output by run id, and records which file it used | `storage_helpers.latest_path()` |
| R3.8 | MUST | A rerun on the same inputs and config gives the same output (deterministic sort, fixed column order) | `test_rerun_changes_nothing` |

### R4. Logging and traceability

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R4.1 | MUST | Four logs per run:<br/>• **run log** (`db/logs/runs/<run_id>.log`): the readable story<br/>• **change log** (`changes/<run_id>.csv`): every value set or changed, with before, after and the rule<br/>• **flag log** (`flags/<run_id>.csv`): every flag with its full message<br/>• **step log** (`steps.csv`): one row per step, all runs | `logging_helpers.py` |
| R4.2 | MUST | **Every changed value is logged before → after with the rule that changed it.** Changes are found by diffing the watched columns, or logged explicitly with `log_change()` | `diff_frames()`, `log_change()` |
| R4.3 | MUST | **Nothing is dropped silently.** Every excluded row is logged with its reason (`log_excluded()`), and step counts reconcile: rows in = rows out + rows excluded | `test_row_counts_reconcile`, `test_excluded_rows_have_reasons` |
| R4.4 | MUST | **Staging keeps the source row untouched** next to a stable row id, so every output value traces back to its source row | `stg_<source>_<run_id>.csv`, `accessory_id()`, `vehicle_id()` |
| R4.5 | MUST | Raw values are kept alongside cleaned ones where cleaning changes meaning (e.g. comment text, part numbers) | `clean_text` keeps raw text |
| R4.6 | SHOULD | The console shows a few before → after **examples per rule** (configurable), and the log file keeps everything. Console and file levels are set in config | `logging.examples_per_rule`, `console_level`, `file_level` |
| R4.7 | SHOULD | Per-run log files are pruned to the last N runs (`keep_runs`); the cross-run tables (`steps.csv`, `*_runs.csv`) are never pruned | `prune_runs()` |

### R5. Flags and the message catalogue

```mermaid
flowchart LR
    C["Code finds a problem<br/>log_flag(ctx, step, row_key, CODE,<br/>checked=..., found=..., **facts)"] --> M["messages.yaml<br/>severity · message{facts} · causes · fix"]
    M --> F["Flag log (every flag, full text)"]
    M --> D{severity}
    D -->|fatal| X["Run stops · status failed"]
    D -->|error / warning| RV["Review file<br/>(code · checked · found · causes · fix)"]
    D -->|info| LG["Run log only"]
    RV --> V{"Verified fact<br/>explains it?"}
    V -->|yes| I["Drops to info · leaves review<br/>listed in verified_flags_&lt;run_id&gt;.csv"]
    V -->|no| P["A person acts on the fix steps"]
```

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R5.1 | MUST | **Every problem is a coded flag**, `<PIPELINE>_<STAGE>_<WHAT>`. Pipeline prefixes: `CONFG` (config), `VEH` (vehicle ingest), `ACCESS` (accessories); a new OEM keeps them. Stages: `SRC, DB, STGNG, YEAR, CLEAN, PARSE, RESOLVE, VALID, LOOKUP, COVER, DQ, EXPORT, WRITE, VERIFY` | `config/messages.yaml` header |
| R5.2 | MUST | **Wording lives in `messages.yaml`, never in code.** The code passes only the facts. Each entry has `severity`, a one-sentence `message` with `{placeholders}`, `facts`, `causes` (most likely first) and numbered `fix` steps that name the file or command | `message_helpers.message_for()` |
| R5.3 | MUST | Four severities with fixed meaning:<br/>• `fatal`: run stops<br/>• `error`: row or key can't be used, goes to review<br/>• `warning`: used but needs a look, goes to review<br/>• `info`: log only | README *Flags and messages* |
| R5.4 | MUST | Every flag also records **what was checked** and **what was found**, so the review row explains itself without opening the code | `log_flag(..., checked=, found=)` |
| R5.5 | MUST | A missed lookup is flagged **once per key, not once per row**, with the number of rows it affects | `ACCESS_LOOKUP_*` |
| R5.6 | MUST | **A test keeps code and catalogue in sync both ways:** every code used in `pipeline/` exists in the catalogue, every catalogue entry is used, every entry fills with its facts, and a missing fact or unknown code fails loudly | `tests/test_messages.py` |

### R6. Data selection: year windows

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R6.1 | MUST | **One model-year window per pipeline**, in `pipeline.yaml` under `datasets:`. It's worked out at run start and may be relative (`current_year - 2`), so it moves on each January with no edit. An empty max means no upper limit | `load_settings()`, `_resolve_window()` |
| R6.2 | MUST | Every step that selects data uses its window, and **a downstream pipeline reads only upstream rows inside its own window**. Out-of-window data can't cause false flags | `within: vw_models` |
| R6.3 | MUST | The year rule is explicit per dataset: `single_year` (keep the row if the year is inside) or `range_overlap` (keep a range that overlaps, then clip it to the window). Clipping is logged | `year_rule`, `ACCESS_YEAR_CLIPPED` |

### R7. Matching: lookup, not merge

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R7.1 | MUST | The upstream database is turned into an **index keyed by the match key** (VW: `make, model, submodel, year`). Each accessory row gets a key, and **only the unique keys are looked up**: 1,028 rows need 29 lookups. Nothing merged is saved | `lookup_helpers.py` |
| R7.2 | MUST | Each lookup runs a **fixed list of checks**, and records each one in a lookup table with one row per key. VW's checks:<br/>• **C1:** name known<br/>• **C2:** key in the DB<br/>• **C3:** year declared in config<br/>• **C4:** where the known years are (before, after, gap)<br/>• **C5:** the config's review status | `db/dq/accessory_lookup_<run_id>.csv` |
| R7.3 | MUST | **Coverage runs the other way too:** upstream records in the window with no accessory rows are flagged | `ACCESS_COVER_VEHICLE_NO_PARTS` |
| R7.4 | MUST | Names are resolved through **one shared alias list** used by both pipelines (e.g. `GTI` → `Golf GTI`) | `models.yaml` |
| R7.5 | SHOULD | The result is one DataFrame per model name, plus a **variant label** built from standardized fields in a configured order (`Base` when none apply), so labels read the same across years | `accessories.yaml` → `variant` |

### R8. Never guess

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R8.1 | MUST | A value is restored or corrected only when the **source proves it**. Part numbers are never padded: the full part number must be proven from `make&model` | `part_numbers` step, idea 008 |
| R8.2 | MUST | Each such proof is recorded per row (same / restored / not proven, and why) | `part_number_check_<run_id>.csv` |
| R8.3 | MUST | **A proof-rate threshold stops the run** when too much can't be proven (VW: more than 1% of part numbers) | `accessories.yaml` → `part_number.max_unproven_share: 0.01` |
| R8.4 | MUST | An ambiguous value is resolved only with evidence from config (e.g. a lone `Black` becomes `Black Edition` only where that vehicle's option set offers it). Otherwise it's flagged | `resolve_helpers.py` |
| R8.5 | MUST | Unit conversions are declared in config with their rule. Suspect values are corrected by a stated rule and flagged, never silently | `units:`, `ACCESS_CLEAN_UNIT_CORRECTED` |

### R9. Human-verified facts

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R9.1 | MUST | People record what they confirmed in the per-model config under `verified:`, with `reason`, `verified_by` and `verified_on`. Years are listed one by one, never as a range | `vehicles/*.yaml` |
| R9.2 | MUST | A final **verify** step in each pipeline applies the facts:<br/>• `never_offered` years drop matching availability flags to info<br/>• `no_parts_expected` with an `until` date drops no-parts flags until that date, then they return as `ACCESS_VERIFY_EXPIRED`<br/>• option-level `never_offered` guards the data | `verify_helpers.verify_flags()` |
| R9.3 | MUST | **Nothing is deleted.** A verified flag keeps its original severity in the flag log and is listed in `verified_flags_<run_id>.csv` | `verified_report()` |
| R9.4 | MUST | **Contradictions are errors:** data that contradicts a fact raises `VEH_VERIFY_CONTRADICTED` / `ACCESS_VERIFY_CONTRADICTED`. A fact that matched nothing is reported as info (`ACCESS_VERIFY_ENTRY_UNUSED`) | `accessory_contradictions()` |
| R9.5 | MUST | Only codes marked `verifiable: true` in the catalogue can be verified (availability codes only, never a fatal), and a test enforces it | `test_only_availability_codes_are_verifiable` |

### R10. Storage

```
db/
├── definitions/  dim_<name>_<run_id>.csv          config as tables
├── staging/      stg_<source>_<run_id>.csv        source rows as read
├── final/        <entity>_<run_id>.csv            the clean database (newest is read downstream)
├── review/       <what>_review_<run_id>.csv       what a person must check: code · checked · found · causes · fix
├── dq/           <check>_<run_id>.csv             per-check evidence (lookup, part numbers, verified flags)
│                 <pipeline>_runs.csv              ONE ROW PER RUN: status, counts, files used and written
└── logs/         runs/<run_id>.log · changes/<run_id>.csv · flags/<run_id>.csv · steps.csv
output/           <run_id>.xlsx                    the export (git-ignored)
```

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R10.1 | MUST | **One module knows the storage layout.** Every read and write goes through it (`table_path`, `latest_path`, `write_table`, `read_table`, `append_row`) | `storage_helpers.py` |
| R10.2 | MUST | **Nothing is overwritten:** every file is named with its run id. Run outputs are git-ignored; the cross-run summary files are kept | `.gitignore` |
| R10.3 | MUST | Each pipeline appends **one summary row per run** with status, counts and the path of every file it read and wrote. It's the first place to look after a run | `db/dq/accessory_runs.csv` |
| R10.4 | MUST | Written tables have a fixed column order and a deterministic sort | `write_table(sort_by=, columns=)` |
| R10.5 | MUST | `db/README.md` documents every table, column and flag code | `db/README.md` |

### R11. Export

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R11.1 | MUST | The export's **final column names and order** are config (`export.columns`, pipeline column → header). A column left out isn't written. The notebook dict keeps pipeline names | `accessories.yaml` → `export` |
| R11.2 | MUST | Only matched rows are exported unless configured otherwise. Unmatched rows stay in the review file | `include_unmatched: false` |
| R11.3 | MUST | Identifier cells (part numbers) are written as **Excel text**, so Excel can't drop leading zeros again | export step |
| R11.4 | MUST | A locked output file (open in Excel) is a fatal with a fix, not a crash | `ACCESS_EXPORT_FILE_LOCKED` |

### R12. Quality gates and tests

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R12.1 | MUST | **Unit tests per helper module**, using real examples from the data (e.g. `ID.4 PRO S AWD` → trim `PRO S`) | `tests/test_*_helpers.py` |
| R12.2 | MUST | **Every broken-config case has a test** that checks its `CONFG_` code and message | `test_config_helpers.py` |
| R12.3 | MUST | **End-to-end tests on the real files:**<br/>• row counts reconcile<br/>• every step is logged<br/>• every changed value is in the change log<br/>• excluded rows have reasons<br/>• a rerun changes nothing<br/>• changing one keyword changes only the affected rows<br/>• the year window caps the run | `test_end_to_end.py`, `test_accessories_end_to_end.py` |
| R12.4 | MUST | The catalogue sync test (R5.6) and the verifiable-codes test (R9.5) | `test_messages.py` |
| R12.5 | MUST | A **baseline table** of the real-run numbers (rows read, in window, unique, keys found/missed, exported rows, sheets) is updated after every build, so a change in the numbers is visible | `planning/README.md#baseline` |
| R12.6 | MUST | The full suite (`python -m pytest -q` from the OEM folder) and both real runs pass before any merge | `CLAUDE.md` |

### R13. Work process: tracked automatically

```mermaid
stateDiagram-v2
    [*] --> Idea: new task (changes code, config behaviour or outputs)
    Idea --> Plan: user approves every decision (NNN-D1..)
    Plan --> Build: user approves the plan (NNN-P)
    Build --> Build: Checkpoint line updated at each phase end
    Build --> Completed: tests + real runs pass, user signs off (NNN-T)
    Idea --> Dropped: with the reason
    Plan --> Dropped
    Completed --> [*]
```

| ID | Level | Requirement | VW reference |
|---|---|---|---|
| R13.1 | MUST | Every change to pipeline code, config behaviour or outputs goes **Idea → Plan → Build → Completed**, with a user approval at each gate. Questions, investigations and doc-only fixes don't need an idea | `CLAUDE.md` |
| R13.2 | MUST | Ideas, plans and completion records share one number `NNN`. Each starts with the five-field header (`Status`, `Updated`, `Next`, `Links`, `Summary`) and uses the fixed status words | `planning/README.md` |
| R13.3 | MUST | A `Building` plan carries a `**Checkpoint:**` line, so an interrupted session resumes from the first unticked task after checking `git status` and the tests | `planning/README.md` |
| R13.4 | MUST | **Item IDs say where to look:** `NNN-Kn` (kinds: `D` decision, `T` testing sign-off, `P` plan approval, `U` user task, `A` Claude task, `S` data-source question) or `DInn-Sn` for a data issue. Open items live in `open_items.md` | idea 015 |
| R13.5 | MUST | **A test keeps the planning docs in step:** headers, index, statuses, open items and ID references | `tests/test_planning_docs.py` |
| R13.6 | MUST | Data issues found in the source files are recorded once in `planning/data_issues.md` (`DI-NN`, `DV-NN`), with a summary table at the top | `planning/data_issues.md` |
| R13.7 | MUST | An OEM `CLAUDE.md` holds the working rules for that folder: session start (resume first), the four stages, standing rules (e.g. never pad part numbers), and the git rules. It's loaded automatically when the folder is opened | `source_code/VW/CLAUDE.md` |

### R14. Documentation set

| ID | Level | Doc | Holds |
|---|---|---|---|
| R14.1 | MUST | `README.md` | requirements, install, run, exit codes, where to look after a run, configuration, how to handle new vehicles or a new file |
| R14.2 | MUST | `ARCHITECTURE.md` | purpose, system context, principles, components, each pipeline step with a worked example from real data, cross-cutting mechanisms, storage, data challenges, quality gates, extending, limitations |
| R14.3 | MUST | `db/README.md` | every table, column and flag code |
| R14.4 | MUST | `CHANGELOG.md` | one entry per build or completion, with the commit |
| R14.5 | SHOULD | `assets/` taxonomy guide | the OEM's vehicle naming rules, if the vehicle text needs parsing |

---

## 3. Adoption checklist for a new OEM (build order)

Use Kia as the example. Each step ends with something that runs and is tested before the next starts.

| # | Step | Produces | Requirements |
|---|---|---|---|
| 1 | **Data analysis.** Profile both source files: columns, header row, key fields, year ranges, duplicates, leading zeros, units, text noise, name differences between the two files. Record every issue as `DI-NN` | `planning/data_issues.md`, analysis notebook | R13.6 |
| 2 | **Idea 001 (vehicle ingest design):** the taxonomy, the match key, the year windows and the decisions. Get the decisions approved | `planning/ideas/001_*_design.md` | R13.1 |
| 3 | **Skeleton:** create the folder, `requirements.txt`, `CLAUDE.md`, `.gitignore` (run outputs), and the copied framework modules (section 4) with their tests passing | `source_code/<OEM>/` | R1.1, R1.4 |
| 4 | **Config + validation:**<br/>• `pipeline.yaml`, `categories.yaml`, `models.yaml`, `keywords.yaml`, `messages.yaml`<br/>• `vehicles/_template.yaml` and the scaffold script<br/>• a `CONFG_` test for each broken case | `config/`, `new_vehicle.py` | R2.x, R12.2 |
| 5 | **Vehicle ingest:** steps through `run_step`; staging, year window, clean, parse, resolve, validate, verify, write. End-to-end tests on the real export | `run_ingest.py`, `db/final/` | R3–R6, R9, R12.3 |
| 6 | **Accessory pipeline:** ingest with the real layout, part-number proof, text cleaning, dedupe, units, name resolution, lookup per key, coverage, data-quality rules, verify, export | `run_accessories.py`, `output/` | R7, R8, R11 |
| 7 | **Catalogue sync + planning tests** | `test_messages.py`, `test_planning_docs.py` | R5.6, R13.5 |
| 8 | **Docs + baseline:** README, ARCHITECTURE (with worked examples from the real data), `db/README.md`, CHANGELOG; the baseline table from the real runs | docs | R14, R12.5 |
| 9 | **Review:** each `vehicles/<model>.yaml` checked by a person and set to `reviewed`; verified facts added for confirmed gaps | config | R2.6, R9 |

---

## 4. What to reuse from VW, and what is OEM-specific

| Part | Reuse | Notes |
|---|---|---|
| `logging_helpers.py` (run context, `run_step`, change/flag/step logs, `fatal`, run status, pruning) | **Copy as is** | Change only the id helpers (`accessory_id`, `vehicle_id`) if the OEM's keys differ |
| `message_helpers.py` | **Copy as is** | — |
| `storage_helpers.py` | **Copy as is** | — |
| `verify_helpers.py` | Copy, adapt | The fact kinds stay; the match key fields may change |
| `config_helpers.py` | Copy the **pattern** (collect all problems, `CONFG_` codes, windows, version hash, definitions export) | The loaders and checks follow the OEM's config files |
| `lookup_helpers.py` | Copy the **pattern** (index, unique keys, checks C1–C5, coverage) | The match key is OEM-specific |
| `ingest`, `clean`, `parse`, `resolve`, `validate`, `accessory`, `text` helpers | Reference only | Driven by the OEM's data; reuse functions where the data problem is the same (e.g. HTML in comments, leading zeros) |
| `messages.yaml` | Copy the `CONFG_` entries and the structure | Add the OEM's own `VEH_` / `ACCESS_` codes as the steps are built |
| Tests | Copy the framework tests (`test_logging_helpers`, `test_messages`, `test_planning_docs`) | End-to-end tests are written against the OEM's real files |
| Planning (`planning/README.md`, header format, `open_items.md`, `data_issues.md`) | **Copy the structure** | Start numbering at 001 |

**Note on duplication:** copying the framework modules into each OEM folder is the quickest start, but a fix to `run_step` would then need making in every OEM. Once a second OEM runs in this format, move the unchanged framework modules (logging, messages, storage, verify) into one shared package and have each OEM import them.

---

## 5. Definition of done (per OEM)

- [ ] Both pipelines run from the OEM folder with defaults, and end with the summary line and the right exit code (R1)
- [ ] No OEM fact in code: a new model, word, year, column or message is a config change (R2.1)
- [ ] A broken config stops the run before any data is read, with `CONFG_` codes for every problem (R2.3)
- [ ] Every step goes through `run_step`; row counts reconcile; every change and exclusion is logged with its rule or reason (R3, R4)
- [ ] Every problem is a catalogue flag with checked / found / causes / fix; the sync test passes (R5)
- [ ] Year windows in config; downstream reads only its window (R6)
- [ ] Lookup per unique key with a lookup table; coverage both ways (R7)
- [ ] Nothing guessed; proof recorded; threshold stops the run (R8)
- [ ] Verified facts applied in a final step; nothing deleted; contradictions are errors (R9)
- [ ] Every file named with its run id; one summary row per run; `db/README.md` complete (R10)
- [ ] Export columns from config; identifiers written as text (R11)
- [ ] Full test suite and both real runs pass; baseline recorded (R12)
- [ ] Planning docs in step and tested; data issues recorded (R13)
- [ ] README, ARCHITECTURE, `db/README.md`, CHANGELOG written (R14)

---

## Appendix A. Glossary

| Term | Meaning |
|---|---|
| Run id | `<pipeline>_<YYYYMMDD_HHMMSS>`; names every file a run writes |
| Flag | A coded problem record: code, severity, message, checked, found, causes, fix |
| Catalogue | `config/messages.yaml`: the wording of every flag |
| Match key | The fields that join an accessory row to vehicles (VW: make, model, submodel, year) |
| Option set | What a model can have in a year range (`vehicles/<model>.yaml`) |
| Verified fact | Something a person confirmed, recorded in config with reason, who and when |
| Year window | The model years a pipeline works on, worked out at run start |
| Review file | Everything a person must act on, one row per issue with the fix |
| Baseline | The real-run numbers after each build, kept in `planning/README.md` |

## Appendix B. How the existing `accy_v2` pipelines compare

For context when moving an `accy_v2` OEM (Hyundai, Genesis, Mazda, Mitsubishi, Honda) to this format:

| Area | VW format | `accy_v2` today |
|---|---|---|
| Messages | Catalogue with causes and fix, sync-tested | Free-text `issue_description` per DQ rule |
| Step logging | One wrapper, before → after per value | Pipeline log and DQ JSON; no per-value change log |
| Matching | Lookup per unique key against the OEM's own vehicle DB; checks recorded per key | Search engine per trim against the shared `db_vehicle_models.csv`; ADS refresh |
| Config validation | All problems collected with `CONFG_` codes before any data is read | Partial |
| Human-verified facts | In config, applied in a verify step | None |
| Run summary | One row per run, with files used | Output, DQ report, log per run |
| Work tracking | Idea → Plan → Build → Completed, tested | `planning/` docs, CHANGELOG |
