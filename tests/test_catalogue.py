import json
from pathlib import Path

from pitchprob.data.catalogue_audit import (
    audit_statsbomb_catalogue,
    catalogue_audit_from_dict,
)


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def test_audit_finds_duplicates_missing_and_malformed_files(tmp_path):
    write_json(
        tmp_path / "competitions.json",
        [
            {
                "competition_id": 1,
                "season_id": 10,
                "competition_name": "League",
                "season_name": "2020",
                "competition_gender": "male",
                "country_name": "Test",
            },
        ],
    )
    write_json(
        tmp_path / "matches/1/10.json",
        [
            {"match_id": 100, "match_date": "2020-01-01", "match_week": 1},
            {"match_id": 100, "match_date": "2020-01-02", "match_week": 2},
            {"match_id": 101, "match_date": "2020-01-03", "match_week": 3},
            {"match_id": 102, "match_date": "2020-01-04", "match_week": 4},
            {"match_id": 103, "match_date": "2020-01-05", "match_week": 5},
        ],
    )
    write_json(tmp_path / "events/100.json", [{"id": "event-a"}, {"id": "event-a"}])
    write_json(tmp_path / "events/103.json", [])
    (tmp_path / "events/101.json").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "events/101.json").write_text("{broken", encoding="utf-8")

    audit = audit_statsbomb_catalogue(tmp_path)
    season = audit.seasons[0]
    assert season.duplicate_match_ids == [100]
    assert audit.duplicate_match_ids == [100]
    assert season.duplicate_event_ids == ["event-a"]
    assert season.missing_event_match_ids == [101, 102]
    assert season.empty_event_match_ids == [103]
    assert len(audit.malformed_files) == 1
    assert not season.complete
    restored = catalogue_audit_from_dict(json.loads(json.dumps(audit.to_dict())))
    assert restored.seasons[0].empty_event_match_ids == [103]


def test_audit_reports_non_object_competition_entries(tmp_path):
    write_json(
        tmp_path / "competitions.json",
        ["bad entry", {"competition_id": 3, "season_id": 30, "competition_name": "League"}],
    )
    audit = audit_statsbomb_catalogue(tmp_path)
    assert len(audit.seasons) == 1
    assert any("not an object" in row["error"] for row in audit.malformed_files)


def test_audit_marks_missing_match_file_incomplete(tmp_path):
    write_json(
        tmp_path / "competitions.json",
        [
            {
                "competition_id": 2,
                "season_id": 20,
                "competition_name": "Cup",
                "season_name": "2021",
            },
        ],
    )
    audit = audit_statsbomb_catalogue(tmp_path)
    assert audit.seasons[0].match_count == 0
    assert not audit.seasons[0].complete


def test_audit_marks_complete_competition_season(tmp_path):
    write_json(
        tmp_path / "competitions.json",
        [{"competition_id": 4, "season_id": 40, "competition_name": "League"}],
    )
    write_json(
        tmp_path / "matches/4/40.json",
        [{"match_id": 400, "match_date": "2020-01-01", "match_week": 1}],
    )
    write_json(tmp_path / "events/400.json", [{"id": "event-400"}])
    audit = audit_statsbomb_catalogue(tmp_path)
    assert audit.seasons[0].complete
    assert audit.seasons[0].matches[0].match_id == 400
