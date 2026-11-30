"""StatsBomb-to-SPADL conversion using socceraction's canonical converter.

The library adapter is kept separate from the PitchProb column contract so source
events, canonical actions, and downstream task tables remain traceable.
"""

from __future__ import annotations

import importlib.metadata
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

LOGGER = logging.getLogger(__name__)
SUPPORTED_SOCCERACTION = ("1.5.3", "1.6.0")
SPADL_FIELD_LENGTH = 105.0
SPADL_FIELD_WIDTH = 68.0
PITCHPROB_FIELD_LENGTH = 120.0
PITCHPROB_FIELD_WIDTH = 80.0
REQUIRED_EVENT_COLUMNS = {
    "game_id",
    "event_id",
    "period_id",
    "timestamp",
    "team_id",
    "player_id",
    "type_name",
    "location",
    "extra",
}
PITCHPROB_ACTION_COLUMNS = [
    "match_id",
    "action_id",
    "source_event_id",
    "source_event_is_derived",
    "source_possession_id",
    "period_id",
    "time_seconds",
    "team_id",
    "player_id",
    "start_x",
    "start_y",
    "end_x",
    "end_y",
    "type_id",
    "result_id",
    "bodypart_id",
    "competition_id",
    "season_id",
]


def _version_tuple(value: str) -> tuple[int, ...]:
    import re

    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", value)
    if match is None:
        raise RuntimeError(f"Could not parse installed socceraction version: {value}")
    return tuple(int(part) for part in match.groups())


def _check_socceraction_version() -> str:
    try:
        version = importlib.metadata.version("socceraction")
    except importlib.metadata.PackageNotFoundError as exc:
        raise RuntimeError("Install PitchProb with its declared socceraction dependency") from exc
    if not (
        _version_tuple(SUPPORTED_SOCCERACTION[0])
        <= _version_tuple(version)
        < _version_tuple(SUPPORTED_SOCCERACTION[1])
    ):
        raise RuntimeError(
            f"Unsupported socceraction version {version}; supported versions are "
            f">={SUPPORTED_SOCCERACTION[0]},<{SUPPORTED_SOCCERACTION[1]}"
        )
    return version


def convert_match(
    data_root: str | Path,
    match_id: int,
    competition_id: int,
    season_id: int,
    *,
    xy_fidelity_version: int | None = None,
    shot_fidelity_version: int | None = None,
) -> pd.DataFrame:
    """Load one local StatsBomb match, convert to SPADL, and standardize columns.

    ``data_root`` must be the root of a StatsBomb Open Data checkout. socceraction
    1.5.x's local loader validates and normalizes the provider schema. Optional
    fidelity versions (1 or 2) are passed explicitly; when omitted socceraction's
    documented inference is used and recorded in the dataframe attrs.
    """
    if xy_fidelity_version not in (None, 1, 2):
        raise ValueError("xy_fidelity_version must be 1, 2, or None for socceraction inference")
    if shot_fidelity_version not in (None, 1, 2):
        raise ValueError("shot_fidelity_version must be 1, 2, or None for socceraction inference")
    version = _check_socceraction_version()
    root = Path(data_root).expanduser().resolve()
    if not (root / "competitions.json").is_file():
        raise FileNotFoundError(
            f"Not a StatsBomb Open Data root (competitions.json missing): {root}"
        )

    try:
        from socceraction.data.statsbomb import StatsBombLoader
        from socceraction.spadl import statsbomb
    except ImportError as exc:
        raise RuntimeError("socceraction StatsBomb loader/converter could not be imported") from exc

    loader = StatsBombLoader(getter="local", root=str(root))
    games = loader.games(competition_id=competition_id, season_id=season_id)
    game_rows = games.loc[games["game_id"] == match_id]
    if game_rows.empty:
        raise ValueError(
            f"Match {match_id} is not present in competition {competition_id}, season {season_id}"
        )
    home_team_id = int(game_rows.iloc[0]["home_team_id"])
    events = loader.events(game_id=match_id)
    missing_columns = REQUIRED_EVENT_COLUMNS.difference(events.columns)
    if missing_columns:
        raise ValueError(
            "socceraction returned an incompatible StatsBomb event schema; missing columns: "
            + ", ".join(sorted(missing_columns))
        )
    if events.empty:
        raise ValueError(f"Match {match_id} has no events; refusing to create an empty SPADL file")

    kwargs: dict[str, Any] = {}
    if xy_fidelity_version is not None:
        kwargs["xy_fidelity_version"] = xy_fidelity_version
    if shot_fidelity_version is not None:
        kwargs["shot_fidelity_version"] = shot_fidelity_version
    actions = statsbomb.convert_to_actions(events, home_team_id=home_team_id, **kwargs)
    if "original_event_id" not in actions.columns:
        raise ValueError(
            "socceraction output lacks original_event_id; source traceability is unavailable"
        )
    return standardize_actions(
        actions,
        events,
        match_id=match_id,
        competition_id=competition_id,
        season_id=season_id,
        home_team_id=home_team_id,
        socceraction_version=version,
        xy_fidelity_version=xy_fidelity_version,
        shot_fidelity_version=shot_fidelity_version,
    )


def standardize_actions(
    actions: pd.DataFrame,
    events: pd.DataFrame,
    *,
    match_id: int,
    competition_id: int,
    season_id: int,
    home_team_id: int,
    socceraction_version: str,
    xy_fidelity_version: int | None,
    shot_fidelity_version: int | None,
) -> pd.DataFrame:
    """Attach PitchProb IDs/lineage to one canonical socceraction actions table."""
    if "original_event_id" not in actions.columns:
        raise ValueError(
            "socceraction output lacks original_event_id; source traceability is unavailable"
        )
    possession_column = "possession_id" if "possession_id" in events.columns else "possession"
    if "event_id" not in events.columns:
        raise ValueError(
            "StatsBomb source events lack event_id; source traceability is unavailable"
        )
    standardized = actions.copy()
    standardized["source_event_is_derived"] = standardized["original_event_id"].isna()
    # socceraction inserts synthetic dribbles between consecutive event-backed
    # actions. They inherit the following action's event lineage; no standalone raw
    # event exists for these generated movements.
    standardized["original_event_id"] = standardized["original_event_id"].bfill()
    if standardized["original_event_id"].isna().any():
        raise ValueError("At least one SPADL action cannot be linked to a source event ID")
    if possession_column in events.columns:
        possession_by_event = dict(zip(events["event_id"].astype(str), events[possession_column]))
        standardized["source_possession_id"] = (
            standardized["original_event_id"].astype(str).map(possession_by_event)
        )
    else:
        standardized["source_possession_id"] = pd.NA
        LOGGER.warning(
            "StatsBomb schema has no possession identifier; retaining event-level traceability only"
        )
    standardized = standardized.rename(
        columns={"game_id": "match_id", "original_event_id": "source_event_id"}
    )
    standardized["match_id"] = match_id
    standardized["competition_id"] = competition_id
    standardized["season_id"] = season_id
    standardized["action_id"] = range(len(standardized))
    missing = set(PITCHPROB_ACTION_COLUMNS).difference(standardized.columns)
    if missing:
        raise ValueError(
            "SPADL conversion did not produce required fields: " + ", ".join(sorted(missing))
        )
    if standardized["team_id"].isna().any():
        raise ValueError(
            "SPADL actions contain missing team_id values; possession direction is unknown"
        )
    for column in ("start_x", "end_x"):
        numeric = pd.to_numeric(standardized[column], errors="raise")
        if (standardized[column].notna() & numeric.isna()).any():
            raise ValueError(f"SPADL coordinate column {column} contains non-numeric values")
        standardized[column] = numeric * (PITCHPROB_FIELD_LENGTH / SPADL_FIELD_LENGTH)
    for column in ("start_y", "end_y"):
        numeric = pd.to_numeric(standardized[column], errors="raise")
        if (standardized[column].notna() & numeric.isna()).any():
            raise ValueError(f"SPADL coordinate column {column} contains non-numeric values")
        standardized[column] = numeric * (PITCHPROB_FIELD_WIDTH / SPADL_FIELD_WIDTH)
    for column, maximum in (
        ("start_x", PITCHPROB_FIELD_LENGTH),
        ("end_x", PITCHPROB_FIELD_LENGTH),
        ("start_y", PITCHPROB_FIELD_WIDTH),
        ("end_y", PITCHPROB_FIELD_WIDTH),
    ):
        values = standardized[column].dropna()
        if ((values < 0.0) | (values > maximum)).any():
            raise ValueError(
                f"SPADL coordinate column {column} lies outside PitchProb bounds [0, {maximum}]"
            )
    # socceraction produces the home-team-right convention. Mirror away actions once
    # so the team possessing the ball attacks right in every PitchProb action row.
    away_actions = standardized["team_id"] != home_team_id
    for x_column, y_column in (("start_x", "start_y"), ("end_x", "end_y")):
        standardized.loc[away_actions, x_column] = (
            PITCHPROB_FIELD_LENGTH - standardized.loc[away_actions, x_column]
        )
        standardized.loc[away_actions, y_column] = (
            PITCHPROB_FIELD_WIDTH - standardized.loc[away_actions, y_column]
        )
    standardized = standardized[PITCHPROB_ACTION_COLUMNS]
    standardized.attrs["socceraction_version"] = socceraction_version
    standardized.attrs["xy_fidelity_version"] = xy_fidelity_version or "inferred_by_socceraction"
    standardized.attrs["shot_fidelity_version"] = (
        shot_fidelity_version or "inferred_by_socceraction"
    )
    standardized.attrs["source"] = "StatsBomb Open Data"
    standardized.attrs["coordinate_system"] = (
        "PitchProb 120x80 grid; possession direction normalized rightward"
    )
    return standardized


def convert_match_to_csv(
    data_root: str | Path,
    match_id: int,
    competition_id: int,
    season_id: int,
    output_path: str | Path,
    **kwargs: Any,
) -> Path:
    """Convert a match and write its standardized SPADL actions as CSV."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    actions = convert_match(data_root, match_id, competition_id, season_id, **kwargs)
    actions.to_csv(output, index=False)
    metadata = {
        "source": actions.attrs["source"],
        "match_id": match_id,
        "competition_id": competition_id,
        "season_id": season_id,
        "socceraction_version": actions.attrs["socceraction_version"],
        "xy_fidelity_version": actions.attrs["xy_fidelity_version"],
        "shot_fidelity_version": actions.attrs["shot_fidelity_version"],
        "coordinate_system": actions.attrs["coordinate_system"],
        "row_count": len(actions),
    }
    output.with_suffix(output.suffix + ".metadata.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return output
