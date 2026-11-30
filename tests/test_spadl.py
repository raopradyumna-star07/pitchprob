import pandas as pd
import pytest

from pitchprob.data.spadl_pipeline import PITCHPROB_ACTION_COLUMNS, standardize_actions


def test_standardizer_preserves_event_and_possession_lineage():
    actions = pd.DataFrame(
        {
            "game_id": [12],
            "original_event_id": ["event-1"],
            "period_id": [1],
            "time_seconds": [1.2],
            "team_id": [4],
            "player_id": [8],
            "start_x": [10.0],
            "start_y": [20.0],
            "end_x": [30.0],
            "end_y": [40.0],
            "type_id": [1],
            "result_id": [1],
            "bodypart_id": [0],
        }
    )
    events = pd.DataFrame({"event_id": ["event-1"], "possession_id": [55]})
    output = standardize_actions(
        actions,
        events,
        match_id=12,
        competition_id=2,
        season_id=3,
        home_team_id=4,
        socceraction_version="1.5.3",
        xy_fidelity_version=2,
        shot_fidelity_version=2,
    )
    assert list(output.columns) == PITCHPROB_ACTION_COLUMNS
    assert output.loc[0, "source_event_id"] == "event-1"
    assert not output.loc[0, "source_event_is_derived"]
    assert output.loc[0, "source_possession_id"] == 55
    assert output.loc[0, "match_id"] == 12
    assert output.loc[0, "start_x"] == pytest.approx(10.0 * 120.0 / 105.0)
    assert output.loc[0, "start_y"] == pytest.approx(20.0 * 80.0 / 68.0)
    assert output.loc[0, "end_x"] == pytest.approx(30.0 * 120.0 / 105.0)
    assert output.loc[0, "end_y"] == pytest.approx(40.0 * 80.0 / 68.0)


def test_standardizer_mirrors_away_actions_once():
    actions = pd.DataFrame(
        {
            "game_id": [12],
            "original_event_id": ["event-2"],
            "period_id": [1],
            "time_seconds": [1.2],
            "team_id": [9],
            "player_id": [8],
            "start_x": [10.0],
            "start_y": [20.0],
            "end_x": [30.0],
            "end_y": [40.0],
            "type_id": [1],
            "result_id": [1],
            "bodypart_id": [0],
        }
    )
    events = pd.DataFrame({"event_id": ["event-2"], "possession_id": [56]})
    output = standardize_actions(
        actions,
        events,
        match_id=12,
        competition_id=2,
        season_id=3,
        home_team_id=4,
        socceraction_version="1.5.3",
        xy_fidelity_version=1,
        shot_fidelity_version=1,
    )
    assert output.loc[0, "start_x"] == 120.0 - 10.0 * 120.0 / 105.0
    assert output.loc[0, "start_y"] == 80.0 - 20.0 * 80.0 / 68.0


def test_synthetic_action_inherits_following_event_lineage():
    actions = pd.DataFrame(
        {
            "game_id": [12, 12, 12],
            "original_event_id": ["event-1", None, "event-2"],
            "period_id": [1, 1, 1],
            "time_seconds": [1.0, 1.5, 2.0],
            "team_id": [4, 4, 4],
            "player_id": [8, 8, 8],
            "start_x": [10.0, 20.0, 30.0],
            "start_y": [20.0, 30.0, 40.0],
            "end_x": [20.0, 30.0, 40.0],
            "end_y": [30.0, 40.0, 50.0],
            "type_id": [1, 21, 1],
            "result_id": [1, 1, 1],
            "bodypart_id": [0, 0, 0],
        }
    )
    events = pd.DataFrame({"event_id": ["event-1", "event-2"], "possession_id": [55, 56]})
    output = standardize_actions(
        actions,
        events,
        match_id=12,
        competition_id=2,
        season_id=3,
        home_team_id=4,
        socceraction_version="1.5.3",
        xy_fidelity_version=1,
        shot_fidelity_version=1,
    )
    assert output.loc[1, "source_event_is_derived"]
    assert output.loc[1, "source_event_id"] == "event-2"
    assert output.loc[1, "source_possession_id"] == 56
