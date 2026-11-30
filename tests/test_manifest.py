from pitchprob.data.catalogue_audit import CatalogueAudit, CompetitionSeasonAudit, MatchRecord
from pitchprob.data.manifest import build_manifest


def make_season(comp_id, name, count=250, *, complete=True, gender="male", country="Country"):
    matches = [
        MatchRecord(
            i + comp_id * 1000,
            comp_id,
            1,
            name,
            "2020/2021",
            f"2020-08-{(i % 28) + 1:02d}",
            i + 1,
            event_file_exists=True,
        )
        for i in range(count)
    ]
    return CompetitionSeasonAudit(
        comp_id,
        1,
        name,
        "2020/2021",
        country,
        gender,
        f"matches/{comp_id}/1.json",
        True,
        count,
        count * 10,
        complete=complete,
        matches=matches,
    )


def test_manifest_uses_big_five_when_available():
    names = ["Premier League", "La Liga", "Bundesliga", "Serie A", "Ligue 1"]
    audit = CatalogueAudit(
        "/local",
        "competitions.json",
        5,
        [make_season(i + 1, n) for i, n in enumerate(names)],
        [],
        5,
        5,
        1250,
        12500,
        [],
        [],
    )
    manifest = build_manifest(
        audit, {"primary_competitions": names, "minimum_matches_per_league": 250}
    )
    assert manifest.fallback_mode == "none"
    assert len(manifest.selected_competitions) == 5
    assert all(row["dataset_role"] == "primary_domestic" for row in manifest.selected_competitions)


def test_manifest_does_not_claim_missing_big_five():
    audit = CatalogueAudit(
        "/local",
        "competitions.json",
        1,
        [make_season(6, "Other League", 260)],
        [],
        1,
        1,
        260,
        2600,
        [],
        [],
    )
    manifest = build_manifest(
        audit,
        {
            "primary_competitions": ["Premier League"],
            "minimum_matches_per_league": 250,
            "minimum_fallback_leagues": 3,
        },
    )
    assert manifest.fallback_mode == "temporal_domain_generalization"
    assert manifest.selected_competitions[0]["competition_name"] == "Other League"
    assert manifest.selected_competitions[0]["dataset_role"] == "fallback_generalization"


def test_manifest_does_not_assume_unknown_gender_is_mens():
    audit = CatalogueAudit(
        "/local",
        "competitions.json",
        1,
        [make_season(7, "Unspecified League", 300, gender="")],
        [],
        1,
        1,
        300,
        3000,
        [],
        [],
    )
    manifest = build_manifest(
        audit, {"primary_competitions": [], "minimum_matches_per_league": 250}
    )
    assert manifest.selected_competitions == []
