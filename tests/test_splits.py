from pitchprob.data.splits import (
    build_chronological_splits,
    build_lolo_split,
    split_domain_shift_matches,
)


def matches_by_matchday(days=20):
    return [
        {
            "match_id": day * 2 + offset,
            "competition_id": 1,
            "season_id": 2020,
            "matchday": day,
            "match_date": f"2020-{1 + day // 28:02d}-{1 + day % 28:02d}",
            "dataset_role": "primary_domestic",
        }
        for day in range(days)
        for offset in range(2)
    ]


def config():
    return {
        "random_seed": 7,
        "fractions": {"train": 0.6, "val_tune": 0.1, "val_cal": 0.1, "test_id": 0.2},
    }


def test_chronological_splits_are_disjoint_ordered_and_deterministic():
    matches = matches_by_matchday()
    first = build_chronological_splits(matches, config())
    second = build_chronological_splits(matches, config())
    assert first.to_dict() == second.to_dict()
    all_ids = [match_id for part in first.partitions.values() for match_id in part]
    assert len(all_ids) == len(set(all_ids)) == len(matches)
    positions = {row["match_id"]: row["matchday"] for row in matches}
    spans = {name: [positions[mid] for mid in ids] for name, ids in first.partitions.items()}
    assert max(spans["train"]) < min(spans["val_tune"])
    assert max(spans["val_tune"]) < min(spans["val_cal"])
    assert max(spans["val_cal"]) < min(spans["test_id"])
    assert not (set(first.partitions["val_tune"]) & set(first.partitions["val_cal"]))


def test_lolo_holdout_and_domain_shift_are_separate():
    rows = matches_by_matchday(8) + [
        {
            "match_id": 1000 + day,
            "competition_id": 2,
            "season_id": 2022,
            "matchday": day,
            "match_date": f"2022-01-{day + 1:02d}",
            "dataset_role": "international",
        }
        for day in range(8)
    ]
    lolo = build_lolo_split(rows, 1)
    assert set(lolo.partitions["test_lolo"]) == {
        row["match_id"] for row in rows if row["competition_id"] == 1
    }
    assert not (set(lolo.partitions["train_dev"]) & set(lolo.partitions["test_lolo"]))
    domain = split_domain_shift_matches(rows)
    assert set(domain["test_domain"]) == {
        row["match_id"] for row in rows if row["dataset_role"] == "international"
    }
