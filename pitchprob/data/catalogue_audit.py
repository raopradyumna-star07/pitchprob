"""Deterministic audit of a local StatsBomb Open Data catalogue."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class MatchRecord:
    """Match-level metadata extracted from one StatsBomb match record."""

    match_id: int
    competition_id: int
    season_id: int
    competition_name: str
    season_name: str
    match_date: str | None = None
    matchday: int | str | None = None
    home_team: str | None = None
    away_team: str | None = None
    event_file: str | None = None
    event_file_exists: bool = False
    event_count: int | None = None


@dataclass
class CompetitionSeasonAudit:
    competition_id: int
    season_id: int
    competition_name: str
    season_name: str
    country_name: str | None
    competition_gender: str | None
    match_file: str
    match_file_exists: bool
    match_count: int
    event_count: int
    competition_international: bool | None = None
    competition_youth: bool | None = None
    missing_event_match_ids: list[int] = field(default_factory=list)
    empty_event_match_ids: list[int] = field(default_factory=list)
    duplicate_match_ids: list[int] = field(default_factory=list)
    duplicate_event_ids: list[str] = field(default_factory=list)
    malformed_files: list[str] = field(default_factory=list)
    complete: bool = False
    matches: list[MatchRecord] = field(default_factory=list)


@dataclass
class CatalogueAudit:
    root: str
    competition_file: str
    competition_count: int
    seasons: list[CompetitionSeasonAudit]
    malformed_files: list[dict[str, str]]
    match_file_count: int
    event_file_count: int
    total_matches: int
    total_events: int
    duplicate_match_ids: list[int]
    duplicate_event_ids: list[str]

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable report with stable field order."""
        return asdict(self)


def _read_json(path: Path, malformed: list[dict[str, str]]) -> Any | None:
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        malformed.append({"path": path.as_posix(), "error": f"{type(exc).__name__}: {exc}"})
        return None


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def audit_statsbomb_catalogue(root: str | Path) -> CatalogueAudit:
    """Audit a StatsBomb Open Data root without changing it.

    Expected layout: ``competitions.json``, ``matches/<competition>/<season>.json``
    and ``events/<match_id>.json``. Completeness requires a readable match file,
    one unique match ID per listed game, and a readable event list for every match.
    """
    root_path = Path(root).expanduser().resolve()
    if not root_path.is_dir():
        raise FileNotFoundError(f"StatsBomb catalogue root is not a directory: {root_path}")
    malformed: list[dict[str, str]] = []
    competition_path = root_path / "competitions.json"
    if not competition_path.is_file():
        raise FileNotFoundError(f"StatsBomb catalogue is missing {competition_path}")
    competitions = _read_json(competition_path, malformed)
    if not isinstance(competitions, list):
        raise TypeError(f"Expected a JSON list in {competition_path}")

    rows: list[CompetitionSeasonAudit] = []
    global_match_ids: Counter[int] = Counter()
    global_event_ids: Counter[str] = Counter()
    match_file_count = event_file_count = total_events = total_matches = 0
    event_counts: dict[int, int | None] = {}
    event_paths = (
        sorted((root_path / "events").glob("*.json")) if (root_path / "events").is_dir() else []
    )
    event_file_count = len(event_paths)
    event_ids_by_match: dict[int, list[str]] = {}
    event_readable: dict[int, bool] = {}

    for event_path in event_paths:
        match_id = _as_int(event_path.stem)
        payload = _read_json(event_path, malformed)
        if match_id is None:
            continue
        if not isinstance(payload, list):
            if payload is not None:
                malformed.append(
                    {"path": event_path.as_posix(), "error": "Expected a JSON list of events"}
                )
            event_readable[match_id] = False
            event_counts[match_id] = None
            continue
        event_readable[match_id] = True
        event_counts[match_id] = len(payload)
        total_events += len(payload)
        ids: list[str] = []
        for event in payload:
            if isinstance(event, dict) and event.get("id") is not None:
                ids.append(str(event["id"]))
        event_ids_by_match[match_id] = ids
        global_event_ids.update(ids)

    if not competition_path.is_file():
        raise FileNotFoundError(f"StatsBomb catalogue is missing {competition_path}")

    def competition_sort_key(value: Any) -> tuple[str, str]:
        if not isinstance(value, dict):
            return "", ""
        return str(value.get("competition_id", "")), str(value.get("season_id", ""))

    for competition in sorted(competitions, key=competition_sort_key):
        if not isinstance(competition, dict):
            malformed.append(
                {"path": competition_path.as_posix(), "error": "Competition entry is not an object"}
            )
            continue
        comp_id = _as_int(competition.get("competition_id"))
        season_id = _as_int(competition.get("season_id"))
        if comp_id is None or season_id is None:
            malformed.append(
                {
                    "path": competition_path.as_posix(),
                    "error": "Competition entry lacks numeric competition_id or season_id",
                }
            )
            continue
        comp_name = str(competition.get("competition_name", "Unknown competition"))
        season_name = str(competition.get("season_name", "Unknown season"))
        match_path = root_path / "matches" / str(comp_id) / f"{season_id}.json"
        local_malformed_start = len(malformed)
        raw_matches = _read_json(match_path, malformed) if match_path.exists() else None
        is_list = isinstance(raw_matches, list)
        if raw_matches is not None and not is_list:
            malformed.append(
                {"path": match_path.as_posix(), "error": "Expected a JSON list of matches"}
            )
        match_file_count += int(match_path.is_file())
        matches: list[MatchRecord] = []
        ids: list[int] = []
        if is_list:
            for item in raw_matches:
                if not isinstance(item, dict) or _as_int(item.get("match_id")) is None:
                    malformed.append(
                        {
                            "path": match_path.as_posix(),
                            "error": "Match entry lacks a numeric match_id",
                        }
                    )
                    continue
                match_id = int(item["match_id"])
                ids.append(match_id)
                global_match_ids[match_id] += 1
                event_path = root_path / "events" / f"{match_id}.json"
                exists = event_path.is_file()
                events_count = event_counts.get(match_id) if exists else None
                matches.append(
                    MatchRecord(
                        match_id=match_id,
                        competition_id=comp_id,
                        season_id=season_id,
                        competition_name=comp_name,
                        season_name=season_name,
                        match_date=str(item.get("match_date")) if item.get("match_date") else None,
                        matchday=item.get("match_week", item.get("matchday")),
                        home_team=(item.get("home_team") or {}).get("home_team_name")
                        if isinstance(item.get("home_team"), dict)
                        else None,
                        away_team=(item.get("away_team") or {}).get("away_team_name")
                        if isinstance(item.get("away_team"), dict)
                        else None,
                        event_file=event_path.relative_to(root_path).as_posix() if exists else None,
                        event_file_exists=exists and event_readable.get(match_id, False),
                        event_count=events_count,
                    )
                )
        duplicate_ids = sorted(mid for mid, n in Counter(ids).items() if n > 1)
        missing = sorted(m.match_id for m in matches if not m.event_file_exists)
        empty_events = sorted(
            m.match_id for m in matches if m.event_file_exists and m.event_count == 0
        )
        local_malformed = [
            x["path"]
            for x in malformed[local_malformed_start:]
            if x["path"] == match_path.as_posix()
        ]
        row_event_ids = [
            event_id for m in matches for event_id in event_ids_by_match.get(m.match_id, [])
        ]
        row_duplicates = sorted(k for k, n in Counter(row_event_ids).items() if n > 1)
        season_complete = bool(
            match_path.is_file()
            and is_list
            and not local_malformed
            and not duplicate_ids
            and not missing
            and not empty_events
            and not row_duplicates
        )
        total_matches += len(matches)
        rows.append(
            CompetitionSeasonAudit(
                competition_id=comp_id,
                season_id=season_id,
                competition_name=comp_name,
                season_name=season_name,
                country_name=competition.get("country_name"),
                competition_gender=competition.get("competition_gender"),
                match_file=match_path.relative_to(root_path).as_posix(),
                match_file_exists=match_path.is_file(),
                match_count=len(matches),
                event_count=sum(m.event_count or 0 for m in matches),
                competition_international=(
                    competition.get("competition_international")
                    if isinstance(competition.get("competition_international"), bool)
                    else None
                ),
                competition_youth=(
                    competition.get("competition_youth")
                    if isinstance(competition.get("competition_youth"), bool)
                    else None
                ),
                missing_event_match_ids=missing,
                empty_event_match_ids=empty_events,
                duplicate_match_ids=duplicate_ids,
                duplicate_event_ids=row_duplicates,
                malformed_files=sorted(set(local_malformed)),
                complete=season_complete,
                matches=sorted(
                    matches, key=lambda m: (m.match_date or "", str(m.matchday or ""), m.match_id)
                ),
            )
        )

    global_duplicates = sorted(match_id for match_id, n in global_match_ids.items() if n > 1)
    # Duplicate match identifiers spanning competition-season files invalidate every
    # affected row as well, so downstream selection cannot accidentally include them.
    if global_duplicates:
        duplicate_set = set(global_duplicates)
        for row in rows:
            affected = sorted({match.match_id for match in row.matches} & duplicate_set)
            if affected:
                row.duplicate_match_ids = sorted(set(row.duplicate_match_ids) | set(affected))
                row.complete = False

    duplicate_event_ids = sorted(event_id for event_id, n in global_event_ids.items() if n > 1)
    if duplicate_event_ids:
        duplicate_event_set = set(duplicate_event_ids)
        for row in rows:
            season_event_ids = {
                event_id
                for match in row.matches
                for event_id in event_ids_by_match.get(match.match_id, [])
            }
            affected_events = sorted(season_event_ids & duplicate_event_set)
            if affected_events:
                row.duplicate_event_ids = sorted(
                    set(row.duplicate_event_ids) | set(affected_events)
                )
                row.complete = False

    return CatalogueAudit(
        root=str(root_path),
        competition_file="competitions.json",
        competition_count=len(competitions),
        seasons=rows,
        malformed_files=sorted(malformed, key=lambda x: (x["path"], x["error"])),
        match_file_count=match_file_count,
        event_file_count=event_file_count,
        total_matches=total_matches,
        total_events=total_events,
        duplicate_match_ids=global_duplicates,
        duplicate_event_ids=duplicate_event_ids,
    )


def catalogue_audit_from_dict(payload: dict[str, Any]) -> CatalogueAudit:
    """Rehydrate an audit report written by the JSON CLI."""
    seasons: list[CompetitionSeasonAudit] = []
    for raw_row in payload.get("seasons", []):
        row = dict(raw_row)
        row["matches"] = [MatchRecord(**match) for match in row.get("matches", [])]
        seasons.append(CompetitionSeasonAudit(**row))
    return CatalogueAudit(
        root=payload["root"],
        competition_file=payload["competition_file"],
        competition_count=int(payload["competition_count"]),
        seasons=seasons,
        malformed_files=payload.get("malformed_files", []),
        match_file_count=int(payload["match_file_count"]),
        event_file_count=int(payload["event_file_count"]),
        total_matches=int(payload["total_matches"]),
        total_events=int(payload["total_events"]),
        duplicate_match_ids=payload.get("duplicate_match_ids", []),
        duplicate_event_ids=payload.get("duplicate_event_ids", []),
    )
