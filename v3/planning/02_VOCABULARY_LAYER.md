# 02 — Vocabulary Layer (shared vehicle definitions)

**Status:** Draft, for review
**Updated:** 2026-12-23
**Links:** [architecture](01_ARCHITECTURE.md) · [decisions](04_DECISIONS.md)
**Summary:** One set of definitions and normalization rules describes vehicle configurations. The vehicle catalogue pipeline (Chrome, internal DB) and the accessories pipeline both apply it, in their silver step, through the same function. Both sides then use the same words for the same thing, and matching becomes a join instead of a search.

## 1. The problem it solves

The two pipelines describe the same vehicle in different words:

| Accessory file says | Chrome / internal DB says | Same thing |
|---|---|---|
| `Calli`, `Caligraphy` | `Calligraphy` | trim |
| `HEV` | `Hybrid` | powertrain |
| `AWD` | `ALL_WHEEL_DRIVE` | drivetrain |
| `Pref` | `Preferred` | trim |
| `Night Edt.HEV` | `Night Edition Hybrid` | trim + powertrain |
| `7-pass`, `7P` | `7-Passenger` | seating |

If each pipeline cleans its own text, the two sets of rules drift apart and matches fail for reasons nobody sees. accy_v2 handles this partly: per-make `translator.yaml` is applied to both the DB descriptions and the accessory text. v3 makes it a formal layer with one owner.

## 2. What the layer contains

### 2.1 The vehicle configuration model

The attributes a vehicle configuration is described by, and their allowed canonical values:

| Attribute | Example canonical values | Scope |
|---|---|---|
| `make` | `Hyundai`, `Genesis`, `Honda` | global |
| `model` | `Palisade`, `Santa Fe`, `CR-V` | make |
| `model_year` | 2026 | global |
| `trim` | `Preferred`, `Urban`, `Calligraphy` | make, model |
| `powertrain` | `gas`, `hybrid`, `plug-in hybrid`, `electric` | global |
| `drivetrain` | `fwd`, `rwd`, `awd`, `4wd` | global |
| `engine` | `1.6t`, `2.5l` | global |
| `body_style` | `sedan`, `hatchback`, `coupe` | global |
| `series` | `n line`, `x-line` | make, model |
| `package` | `technology`, `black edition` | make |
| `seating` | `5-passenger`, `7-passenger` | global |

### 2.2 The offering

Which configurations actually exist, per make, model and model year: for example, which trims a 2026 Palisade comes in and which powertrains each trim offers. The gold vehicle catalogue produces it, and it is stored as reference data the accessories side can check against:
- "`Calligraphy Hybrid` is offered for the 2026 Palisade, so this row is a candidate."
- "`Night Edition` isn't offered for 2025, so this row goes to review, not into a silent miss."

### 2.3 Normalization rules

| Rule type | Example | What it does |
|---|---|---|
| `expand` | `Edt.` → `Edition`, `Pref` → `Preferred` | Abbreviations |
| `synonym` | `HEV`, `Hybrid`, `Hybride` → `hybrid` | Different words, same value (EN/FR included) |
| `correct` | `Caligraphy` → `Calligraphy` | Known typos |
| `split` | `Night Edt.HEV` → `Night`, `Edt.`, `HEV` | Tokens glued together |
| `classify` | `hybrid` → attribute `powertrain` | Which attribute a token belongs to |
| `drop` | `w/`, `and`, `pkg` (when meaningless) | Noise words |
| `imply` | Tucson `N Line` → powertrain `gas` | Values implied by a trim |

## 3. How both pipelines use it

```
                 vocabulary (one version, e.g. vocab v12)
                    │                         │
Chrome / internal ──┤ normalize_vehicle(...) ├── accessory model + trim text
 description        │                         │
                    ▼                         ▼
          silver.vehicle attributes      silver.accessory_fitment attributes
                    └──── gold: join on equal canonical values ────┘
```

- **One function, one implementation:** `normalize_vehicle(text, make, model, year) → {tokens, attributes, unknown_tokens}`. Both silver steps call it (`normalize_vocabulary` step). No pipeline has its own copy of the rules.
- **Precedence:** model rules > make rules > global rules.
- **Both sides always use the same version.** Silver is rebuilt in full on every run (V3-D30), so a vocabulary change applies to both pipelines on the next run. No replay is needed. The run records the vocabulary's content hash (V3-D31).

## 4. Governance

- **Conflict check at load:** a token that maps to two different canonical values in the same scope stops the load. So does a canonical value that isn't in the configuration model.
- **Golden examples:** a test file of `input text → expected attributes` per make, run in CI. A vocabulary change can't silently break an earlier match.
- **Unknown-token report:** every run lists the tokens neither side recognized, with counts and sample rows. This is how the vocabulary grows: someone reviews the list and adds rules.
- **Generated vs written:** the observed keyword lists (today's `*_keywords.json`, rewritten on every run) become an **output** of the catalogue pipeline, stored as reference data. They are not config. Only the hand-written rules are config.

## 5. File layout (YAML)

```
v3/vocabulary/
  model.yaml                    # attributes and canonical values (2.1)
  global/
    powertrain.yaml  drivetrain.yaml  body_style.yaml  seating.yaml  noise.yaml
  makes/
    hyundai/  rules.yaml  examples.yaml
    honda/    rules.yaml  examples.yaml
    ...
```

```yaml
# makes/hyundai/rules.yaml
make: Hyundai
version: 12
rules:
  - { type: correct, from: "caligraphy", to: "calligraphy" }
  - { type: expand,  from: "calli",      to: "calligraphy" }
  - { type: expand,  from: "pref",       to: "preferred" }
  - { type: split,   pattern: "(?i)edt\\.(?=hev)" }
  - { type: imply,   model: "Tucson", when_trim: "n line", set: { powertrain: "gas" } }
```

The existing per-make `translator.yaml`, `classification.yaml` and `standardization.yaml` in `accy_v2/model_lookup/configs/` are the starting content.
