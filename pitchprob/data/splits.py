"""Leakage-safe chronological and league-holdout match partitioning."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from typing import Any

PARTITION_NAMES = ("train", "val_tune", "val_cal", "test_id")


@dataclass
class SplitResult:
    partitions: dict[str, list[int]]
    counts: dict[str, int]
    boundaries: list[dict[str, Any]]
    seed: int
    design: str = "chronological"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _field(row: Mapping[str, Any], *names: str) -> Any:
    for name in names:
        if name in row:
            return row[name]
    raise ValueError(f"Match record is missing required field; expected one of {names}")


def _group_key(row: Mapping[str, Any], use_matchday: bool) -> tuple[Any, ...]:
    competition = _field(row, "competition_id")
    season = _field(row, "season_id")
    if use_matchday:
        return competition, season, "matchday", str(_field(row, "matchday", "game_day"))
    date = _field(row, "match_date", "game_date")
    if not date:
        raise ValueError("Chronological split requires matchday or match_date for every match")
    return competition, season, "date", str(date)


def _natural_key(value: Any) -> tuple[int, float | str]:
    text = str(value)
    try:
        return 0, float(text)
    except ValueError:
        return 1, text.casefold()


def _sort_match(row: Mapping[str, Any]) -> tuple[str, tuple[int, float | str], int]:
    match_date = str(row.get("match_date", row.get("game_date", "")) or "")
    matchday = str(row.get("matchday", row.get("game_day", "")) or "")
    return match_date, _natural_key(matchday), int(_field(row, "match_id", "id"))


def _nearest_ends(group_sizes: list[int], fractions: list[float]) -> list[int]:
    """Choose deterministic cumulative group ends nearest requested match counts."""
    total = sum(group_sizes)
    cumulative: list[int] = []
    running = 0
    for size in group_sizes:
        running += size
        cumulative.append(running)
    ends: list[int] = []
    previous = 0
    for i, fraction in enumerate(fractions[:-1]):
        target = total * fraction
        remaining_boundaries = len(fractions) - i - 1
        min_end = previous + 1
        max_end = len(group_sizes) - remaining_boundaries
        if min_end > max_end:
            raise ValueError(
                f"Need at least {len(fractions)} distinct matchday/date groups to create "
                f"{len(fractions)} non-empty partitions; found {len(group_sizes)}"
            )
        candidate_ends = range(min_end, max_end + 1)
        # Tie-break toward the earlier group for a conservative, reproducible cutoff.
        end = min(
            candidate_ends,
            key=lambda end_index: (abs(cumulative[end_index - 1] - target), end_index),
        )
        ends.append(end)
        previous = end
    return ends


def build_chronological_splits(
    matches: Iterable[Mapping[str, Any]],
    config: Mapping[str, Any],
) -> SplitResult:
    """Split matches inside each league-season, keeping matchdays intact.

    Fractions are over the full chronological season: default cumulative boundaries
    are 60%, 70%, and 80%, leaving the latest 20% for ``test_id``. If a matchday
    straddles a requested boundary, the nearest whole-matchday boundary is selected.
    A matchday (when supplied for every match in a league-season) is never split.
    """
    fractions = config.get(
        "fractions", {"train": 0.60, "val_tune": 0.10, "val_cal": 0.10, "test_id": 0.20}
    )
    ordered_fractions = [float(fractions[name]) for name in PARTITION_NAMES]
    if any(value <= 0.0 for value in ordered_fractions) or abs(sum(ordered_fractions) - 1.0) > 1e-9:
        raise ValueError("Split fractions must all be positive and sum to 1.0")
    seed = int(
        config.get("random_seed", 42)
    )  # Recorded for downstream reproducibility; no randomization occurs here.

    rows = list(matches)
    ids = [int(_field(row, "match_id", "id")) for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError(
            "Input contains duplicate match IDs; deduplicate or repair the manifest before splitting"
        )
    by_season: dict[tuple[Any, Any], list[Mapping[str, Any]]] = defaultdict(list)
    for row in rows:
        by_season[(_field(row, "competition_id"), _field(row, "season_id"))].append(row)

    partitions = {name: [] for name in PARTITION_NAMES}
    boundary_report: list[dict[str, Any]] = []
    for (competition_id, season_id), season_matches in sorted(
        by_season.items(), key=lambda item: (str(item[0][0]), str(item[0][1]))
    ):
        use_matchday = all(
            row.get("matchday", row.get("game_day")) not in (None, "") for row in season_matches
        )
        grouped: dict[tuple[Any, ...], list[Mapping[str, Any]]] = defaultdict(list)
        for row in season_matches:
            grouped[_group_key(row, use_matchday)].append(row)
        ordered_groups = sorted(
            grouped.items(),
            key=lambda item: min(_sort_match(row) for row in item[1]),
        )
        sizes = [len(group_rows) for _, group_rows in ordered_groups]
        ends = _nearest_ends(sizes, ordered_fractions)
        start_group = 0
        start_match = 0
        for part_index, part_name in enumerate(PARTITION_NAMES):
            end_group = ends[part_index] if part_index < len(ends) else len(ordered_groups)
            assigned = [
                row for _, group_rows in ordered_groups[start_group:end_group] for row in group_rows
            ]
            assigned.sort(key=_sort_match)
            partition_ids = [int(_field(row, "match_id", "id")) for row in assigned]
            partitions[part_name].extend(partition_ids)
            end_match = start_match + len(partition_ids)
            boundary_report.append(
                {
                    "competition_id": competition_id,
                    "season_id": season_id,
                    "partition": part_name,
                    "grouping": "matchday" if use_matchday else "match_date",
                    "requested_fraction": ordered_fractions[part_index],
                    "match_count": len(partition_ids),
                    "matchday_group_count": end_group - start_group,
                    "cumulative_match_count": end_match,
                    "first_match_id": partition_ids[0] if partition_ids else None,
                    "last_match_id": partition_ids[-1] if partition_ids else None,
                }
            )
            start_match = end_match
            start_group = end_group

    combined = [match_id for part in partitions.values() for match_id in part]
    if len(combined) != len(set(combined)) or set(combined) != set(ids):
        raise AssertionError("Internal split error: partitions overlap or omit match IDs")
    return SplitResult(
        partitions, {name: len(partitions[name]) for name in PARTITION_NAMES}, boundary_report, seed
    )


def build_lolo_split(
    matches: Iterable[Mapping[str, Any]],
    held_out_competition_id: int,
    *,
    random_seed: int = 42,
) -> SplitResult:
    """Create a leave-one-league-out partition with the held-out league test-only."""
    rows = list(matches)
    all_ids = [int(_field(row, "match_id", "id")) for row in rows]
    if len(all_ids) != len(set(all_ids)):
        raise ValueError(
            "Input contains duplicate match IDs; repair the manifest before LOLO splitting"
        )
    train_ids: list[int] = []
    test_ids: list[int] = []
    for row in rows:
        match_id = int(_field(row, "match_id", "id"))
        competition_id = int(_field(row, "competition_id"))
        (test_ids if competition_id == held_out_competition_id else train_ids).append(match_id)
    if not test_ids:
        raise ValueError(f"Held-out competition_id {held_out_competition_id} has no matches")
    if not train_ids:
        raise ValueError("LOLO split has no non-held-out matches for development")
    if set(train_ids) & set(test_ids):
        raise AssertionError("LOLO train and held-out test match IDs overlap")
    return SplitResult(
        partitions={"train_dev": sorted(train_ids), "test_lolo": sorted(test_ids)},
        counts={"train_dev": len(train_ids), "test_lolo": len(test_ids)},
        boundaries=[{"held_out_competition_id": held_out_competition_id}],
        seed=int(random_seed),
        design="leave_one_league_out",
    )


def split_domain_shift_matches(
    matches: Iterable[Mapping[str, Any]],
    *,
    random_seed: int = 42,
) -> dict[str, list[int]]:
    """Keep international/domain-shift matches separate from domestic partitions."""
    domestic: list[int] = []
    international: list[int] = []
    for row in matches:
        match_id = int(_field(row, "match_id", "id"))
        role = str(row.get("dataset_role", ""))
        if role == "international":
            international.append(match_id)
        else:
            domestic.append(match_id)
    if set(domestic) & set(international):
        raise AssertionError("Domain-shift partitions overlap")
    return {
        "domestic": sorted(domestic),
        "test_domain": sorted(international),
        "seed": int(random_seed),
    }
