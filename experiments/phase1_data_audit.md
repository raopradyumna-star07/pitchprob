# Phase 1 research decisions: catalogue, manifest, and splits

## Scope

Phase 1 answers whether a local StatsBomb Open Data catalogue is structurally usable
and what exact matches enter the later research dataset. It does not train a model or
assert that any league/season is available. No raw data is checked into this repo.

## Audit contract

The catalogue root is supplied by configuration or CLI, not embedded in code. The
expected source layout is `competitions.json`,
`matches/<competition_id>/<season_id>.json`, and `events/<match_id>.json`. An audit
record includes source IDs, names, country/gender metadata, match IDs, date/matchday,
teams, file presence, event counts, duplicate IDs, and malformed JSON details.

A competition-season is complete only when its match list is readable, match IDs are
unique, listed event files are readable non-empty JSON lists, and event IDs are unique within
that season. This is a structural completeness test; it does not certify that an event
feed has every event StatsBomb intended to publish or that all fields are scientifically
sufficient. Empty event lists are readable but should be reviewed before selection.

## Selection policy

Big Five competition aliases and the minimum selected league size are in
`configs/data.yaml`. Gender is not inferred: only an explicit male/men competition
label is considered for the men's domestic set. Unknown gender, women's/youth
competitions, competitions marked international, and configured cup/tournament names
are not treated as domestic men's leagues. The marker list is a transparent heuristic
and should be reviewed against the emitted catalogue before use.

The desired target is five complete domestic leagues with at least 250 matches per
league. If that target is unavailable, use the largest deterministic set of complete
men's domestic leagues that meets the configured threshold. With fewer than three
qualifying leagues, record `temporal_domain_generalization` and select at most the
single most-supported complete domestic league as a temporal baseline. This status
prevents a small sample from being described as a multi-league result. International
competitions are opt-in and receive their own role in the manifest.

## Split policy

Splits are by match and are applied independently within each competition-season. The
default cumulative cutoffs are 60%, 70%, and 80%, producing train, `val_tune`,
`val_cal`, and `test_id`. Thus the first 80% is the development horizon and the latest
20% is the in-domain test horizon. If matchdays are available for all matches in a
league-season, all matches on a matchday stay together; otherwise dates are grouped.
The nearest feasible whole-group boundaries are chosen, with deterministic earlier
tie-breaking. Exact percentages are not forced by splitting a matchday. Output stores
actual counts and boundary metadata.

LOLO and international/domain-shift partitions are separate definitions. A held-out
league's IDs are isolated from development IDs; international matches are never added
to domestic `test_id`. Random event splitting is disallowed because match events are
dependent and a match-level split is required to limit shared-context leakage.

`val_tune` and `val_cal` are chronological and disjoint. Later model work must use
`val_tune` for model/feature selection and reserve `val_cal` for calibration decisions;
neither may be merged into `test_id`.

## Conversion and geometry boundaries

StatsBomb events are loaded with the local `socceraction` 1.5.x loader, then passed to
its StatsBomb-to-SPADL converter. Unsupported library versions, absent match IDs, and
incompatible event columns produce explicit errors. Coordinate-fidelity overrides can
be configured; otherwise socceraction's documented inference is recorded as the mode.
PitchProb action rows retain match, event, and available possession lineage.
SPADL's 105 × 68 coordinates are rescaled to PitchProb's 120 × 80 grid after conversion.
Away-team actions are then mirrored once with `(120 - x, 80 - y)` so the action-possessing
team attacks right in every row.
The pinned upstream release supports Python 3.9–3.12, so this project declares Python
3.10–3.12 for the integrated conversion environment; no Python 3.13 compatibility is
claimed until socceraction publishes a compatible release.

PitchProb's feature convention is 120 × 80 with the attacking goal at `(120, 40)`.
Mirroring the opposite direction uses `(120 - x, 80 - y)`. The helpers reject invalid
coordinates and return an undefined goal angle for degenerate geometry. Any later
feature construction must apply mirroring once, at a documented boundary.

Action-window censoring ends at period transitions, match transitions, and explicit
half/full-time markers. This is only a reusable boundary primitive; it does not define
VAEP labels or permit windows to cross half-time/full-time.

## Follow-up required before modeling

Run the audit against the intended local data and review malformed files, duplicate
IDs, completeness, league counts, source terms, season choice, and match-day coverage.
Then retain the generated audit, manifest, and split JSON as experiment artifacts
outside Git's ignored raw/processed-data paths when needed for a run. No modeling
should start until these decisions are reviewed against actual audit output.
