# PitchProb

PitchProb is a research-oriented project for football action valuation and probability
estimation. Its first phase establishes a trustworthy, reproducible dataset and
evaluation foundation before any predictive models are built.

## Phase 1: catalogue and evaluation foundation

Phase 1 provides a deterministic audit of local StatsBomb Open Data, an explicit
league/season/match manifest, leakage-safe match-level splits, a canonical
StatsBomb-to-SPADL conversion boundary, coordinate helpers, and action-window
censoring. It does not claim that a particular catalogue is present: the audit and
manifest report what is actually available at the configured data path.

## Expected StatsBomb layout

Point `statsbomb_root` at the root of an existing StatsBomb Open Data checkout:

```text
data/raw/statsbomb/
├── competitions.json
├── matches/
│   └── <competition_id>/<season_id>.json
└── events/
    └── <match_id>.json
```

The audit is read-only. Raw and processed data remain ignored by Git; this project
does not download the dataset automatically. Follow the StatsBomb Open Data terms for
any data you use.

## Setup

Python 3.10–3.12 is supported by the pinned `socceraction` 1.5.x dependency; that
upstream release declares Python `<3.13`. PitchProb modules target Python 3.10 syntax.

```bash
python -m venv .venv
# Activate the environment, then:
pip install -e '.[dev]'
```

The canonical conversion dependency is `socceraction` 1.5.x. Its local StatsBomb
loader checks and normalizes the provider event schema before its StatsBomb SPADL
converter runs. Coordinate-fidelity settings may be pinned in `configs/data.yaml`;
when left unset, `socceraction` infers them, and a JSON sidecar next to each CSV records
the selected library version and fidelity mode. A schema mismatch raises a validation
error instead of being silently accepted.

## Catalogue audit and manifest

Run from the repository root:

```bash
python -m scripts.audit_catalogue data/raw/statsbomb \
  --json data/processed/catalogue_audit.json
python -m scripts.build_manifest \
  --audit data/processed/catalogue_audit.json \
  --config configs/data.yaml
```

The human-readable audit summary reports competition-seasons, match/event counts,
completeness, duplicate IDs, missing event files, and malformed JSON. The JSON report
contains match date, matchday, team names, IDs, gender/country metadata, and file
status. A competition-season is complete only when its match file is readable and
every listed match has a readable event list, with no duplicate match or event IDs.

`configs/data.yaml` contains the Big Five selection aliases, the 250-match league
threshold, fallback policy, configured cup/tournament exclusion markers, international
markers, and data/output paths. If all five
target leagues are not present as complete men's domestic leagues, the manifest selects
the maximal complete domestic set meeting the threshold. If fewer than three such
leagues exist, it explicitly records `temporal_domain_generalization` and selects at
most one best-supported complete domestic league as a temporal baseline. International
data is included only when configured, and is labeled separately.

## Leakage-safe splits

```bash
python -m scripts.build_splits \
  --manifest data/processed/dataset_manifest.json \
  --config configs/splits.yaml \
  --output data/processed/splits.json
```

The default chronological proportions are 60% train, 10% `val_tune`, 10% `val_cal`,
and 20% `test_id`, applied independently inside each competition-season. The first
80% of ordered matchdays form the development horizon; the final 20% is the held-out
in-domain test horizon. Boundaries are chosen at the nearest whole matchday, so actual
counts can differ from requested percentages. Generated output records counts and
cutoffs. LOLO held-out competition IDs and domain-shift evaluation are separate
configuration options; neither is mixed into domestic `test_id`.

Partitions are made from matches/dates/matchdays, never individual events. Random
event-level splitting is prohibited because events from the same match share teams,
game state, tactical context, and temporal structure. Splitting those events across
training and test data would leak match-specific information and make evaluation look
better than it should. `val_tune` and `val_cal` are non-overlapping sequential
partitions for model selection and later calibration, respectively.

## SPADL conversion

```bash
python -m scripts.build_spadl \
  --manifest data/processed/dataset_manifest.json \
  --config configs/data.yaml
```

The conversion boundary is StatsBomb loader → `socceraction` SPADL actions → a
standardized PitchProb CSV table. Each action keeps its match ID, source event ID, and
source possession ID when available, plus competition/season lineage. `socceraction`
SPADL uses 105 × 68 coordinates; PitchProb rescales them to its 120 × 80 grid and
mirrors away-team actions once with `(120 - x, 80 - y)` so the action-possessing team
attacks right. Library-generated dribbles are marked and linked to the following
event's source lineage. This creates the data foundation only; it does not implement
xG, xT, VAEP, or pass-completion models.

## Coordinates and action windows

PitchProb uses a 120 × 80 pitch, with the attacking goal at `(120, 40)`. To normalize
the opposite possession direction it mirrors `(x, y)` to `(120 - x, 80 - y)`. Invalid,
missing, non-finite, and out-of-range coordinates are guarded. `goal_angle` uses
`atan2` and returns no value for invalid or zero-distance geometry.

The action-window helper stops at match ID changes, period changes, and explicit
half-time/full-time markers. It does not build a VAEP target. Downstream targets remain
separate interfaces: xG (shot outcome), xT (state value), VAEP (action value), and pass
completion (pass outcome).

## Tests and checks

```bash
pytest
ruff check pitchprob scripts tests
```

Future stochastic work should call `set_global_seed` from
`pitchprob.data.reproducibility` using the configured seed. Current audit and split
logic is deterministic without random sampling.

Tests use synthetic catalogue fixtures and match rows, so they do not require a local
StatsBomb data download. The conversion integration still requires the declared
`socceraction` dependency and a compatible local data checkout.

## Not implemented yet

No xG, xT, VAEP, or pass-completion model, training loop, labels, or claims about
empirical performance are included. Phase 1 must first be run against the intended
local catalogue and its manifest/split outputs reviewed. Raw data is not committed.
