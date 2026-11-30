"""Build an explicit, auditable dataset manifest from a catalogue audit."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .catalogue_audit import CatalogueAudit, CompetitionSeasonAudit


@dataclass(frozen=True)
class ManifestMatch:
    match_id: int
    competition_id: int
    season_id: int
    competition_name: str
    season_name: str
    match_date: str | None
    matchday: int | str | None
    home_team: str | None
    away_team: str | None
    dataset_role: str
    complete: bool


@dataclass
class DatasetManifest:
    schema_version: int
    source: str
    fallback_mode: str
    selection_policy: dict[str, Any]
    selected_competitions: list[dict[str, Any]]
    selected_seasons: list[dict[str, Any]]
    matches: list[ManifestMatch]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _is_men(row: CompetitionSeasonAudit) -> bool:
    gender = (row.competition_gender or "").casefold().strip()
    # Unknown gender is not silently treated as men's football.
    return (
        gender in {"male", "men", "mens", "men's"}
        and "women" not in row.competition_name.casefold()
    )


def _is_international(row: CompetitionSeasonAudit, markers: list[str]) -> bool:
    if row.competition_international is True:
        return True
    values = f"{row.country_name or ''} {row.competition_name}".casefold()
    return any(marker.casefold() in values for marker in markers)


def _is_domestic_league(row: CompetitionSeasonAudit, excluded_markers: list[str]) -> bool:
    if row.competition_international is True or row.competition_youth is True:
        return False
    folded_name = row.competition_name.casefold()
    return not any(marker.casefold() in folded_name for marker in excluded_markers)


def _league_key(row: CompetitionSeasonAudit) -> tuple[int, str]:
    return row.competition_id, row.competition_name


def _ordered_seasons(rows: list[CompetitionSeasonAudit]) -> list[CompetitionSeasonAudit]:
    return sorted(rows, key=lambda row: (row.competition_id, row.season_id, row.season_name))


def build_manifest(
    audit: CatalogueAudit,
    config: dict[str, Any],
) -> DatasetManifest:
    """Select complete league seasons according to explicit policy configuration.

    The function never infers that the Big Five are present. Competition-name aliases,
    match-count thresholds, and international markers live in ``configs/data.yaml``.
    """
    primary_names = [str(x).casefold() for x in config.get("primary_competitions", [])]
    international_markers = list(config.get("international_markers", ["international"]))
    domestic_exclude_markers = list(config.get("domestic_exclude_markers", []))
    min_matches = int(config.get("minimum_matches_per_league", 250))
    primary_target = int(config.get("primary_league_count", 5))
    fallback_minimum = int(config.get("minimum_fallback_leagues", 3))
    include_international = bool(config.get("include_international", False))
    if min_matches < 1 or primary_target < 1 or fallback_minimum < 1:
        raise ValueError("Manifest policy counts must be positive integers")

    all_rows = _ordered_seasons(audit.seasons)
    complete_men_domestic = [
        row
        for row in all_rows
        if row.complete
        and _is_men(row)
        and _is_domestic_league(row, domestic_exclude_markers)
        and not _is_international(row, international_markers)
    ]
    by_league: dict[tuple[int, str], list[CompetitionSeasonAudit]] = {}
    for row in complete_men_domestic:
        by_league.setdefault(_league_key(row), []).append(row)
    league_totals = {key: sum(row.match_count for row in rows) for key, rows in by_league.items()}

    def is_primary_name(name: str) -> bool:
        folded = name.casefold()
        return any(alias in folded or folded in alias for alias in primary_names)

    primary_leagues = sorted(
        (key for key in by_league if is_primary_name(key[1]) and league_totals[key] >= min_matches),
        key=lambda key: (key[1].casefold(), key[0]),
    )
    primary_leagues = primary_leagues[:primary_target]
    if len(primary_leagues) == primary_target:
        selected_leagues = primary_leagues
        fallback_mode = "none"
        roles = {key: "primary_domestic" for key in selected_leagues}
    else:
        fallback_leagues = sorted(
            (key for key in by_league if league_totals[key] >= min_matches),
            key=lambda key: (-league_totals[key], key[1].casefold(), key[0]),
        )
        if len(fallback_leagues) >= fallback_minimum:
            selected_leagues = fallback_leagues
            fallback_mode = "maximal_complete_domestic_set"
        else:
            # Explicitly switch to temporal/domain generalization rather than labeling
            # a small league sample as a multi-league primary evaluation.
            selected_leagues = sorted(
                by_league,
                key=lambda key: (-league_totals[key], key[1].casefold(), key[0]),
            )[:1]
            fallback_mode = "temporal_domain_generalization"
        roles = {key: "fallback_generalization" for key in selected_leagues}

    included_rows = [row for key in selected_leagues for row in by_league[key]]
    if include_international:
        international_rows = [
            row
            for row in all_rows
            if row.complete
            and _is_men(row)
            and row.competition_youth is not True
            and _is_international(row, international_markers)
        ]
        included_rows.extend(international_rows)
        for row in international_rows:
            roles[_league_key(row)] = "international"

    manifest_matches: list[ManifestMatch] = []
    selected_seasons: list[dict[str, Any]] = []
    for row in _ordered_seasons(included_rows):
        role = roles[_league_key(row)]
        selected_seasons.append(
            {
                "competition_id": row.competition_id,
                "season_id": row.season_id,
                "competition_name": row.competition_name,
                "season_name": row.season_name,
                "country_name": row.country_name,
                "competition_gender": row.competition_gender,
                "competition_international": row.competition_international,
                "competition_youth": row.competition_youth,
                "dataset_role": role,
                "match_count": row.match_count,
                "complete": row.complete,
            }
        )
        manifest_matches.extend(
            ManifestMatch(
                match_id=match.match_id,
                competition_id=match.competition_id,
                season_id=match.season_id,
                competition_name=match.competition_name,
                season_name=match.season_name,
                match_date=match.match_date,
                matchday=match.matchday,
                home_team=match.home_team,
                away_team=match.away_team,
                dataset_role=role,
                complete=row.complete and match.event_file_exists,
            )
            for match in row.matches
        )

    selected_competitions = [
        {
            "competition_id": key[0],
            "competition_name": key[1],
            "competition_gender": next(
                row.competition_gender for row in included_rows if _league_key(row) == key
            ),
            "country_name": next(
                row.country_name for row in included_rows if _league_key(row) == key
            ),
            "dataset_role": roles[key],
            "match_count": league_totals.get(
                key, sum(r.match_count for r in included_rows if _league_key(r) == key)
            ),
        }
        for key in sorted(roles, key=lambda item: (item[1].casefold(), item[0]))
    ]
    manifest_matches.sort(
        key=lambda match: (
            match.competition_id,
            match.season_id,
            match.match_date or "",
            str(match.matchday or ""),
            match.match_id,
        )
    )
    return DatasetManifest(
        schema_version=1,
        source=audit.root,
        fallback_mode=fallback_mode,
        selection_policy={
            "primary_competitions": config.get("primary_competitions", []),
            "primary_league_count": primary_target,
            "minimum_matches_per_league": min_matches,
            "minimum_fallback_leagues": fallback_minimum,
            "domestic_exclude_markers": domestic_exclude_markers,
            "complete_seasons_only": True,
            "include_international": include_international,
        },
        selected_competitions=selected_competitions,
        selected_seasons=selected_seasons,
        matches=manifest_matches,
    )
