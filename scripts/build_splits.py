"""Build deterministic chronological, LOLO, and domain-shift partitions."""

from __future__ import annotations

import argparse
from pathlib import Path

from pitchprob.data.cli import configure_logging, load_yaml, read_json, write_json
from pitchprob.data.splits import (
    build_chronological_splits,
    build_lolo_split,
    split_domain_shift_matches,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest", type=Path, default=Path("data/processed/dataset_manifest.json")
    )
    parser.add_argument("--config", type=Path, default=Path("configs/splits.yaml"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    configure_logging(args.verbose)
    manifest = read_json(args.manifest)
    config = load_yaml(args.config)
    domestic = [
        match
        for match in manifest["matches"]
        if match.get("dataset_role") != "international" and match.get("complete")
    ]
    result = build_chronological_splits(domestic, config)
    output = {"chronological": result.to_dict()}
    lolo = config.get("lolo", {})
    if lolo.get("enabled", False):
        output["lolo"] = {
            str(competition_id): build_lolo_split(
                domestic, int(competition_id), random_seed=int(config.get("random_seed", 42))
            ).to_dict()
            for competition_id in lolo.get("held_out_competition_ids", [])
        }
    domain = config.get("domain_shift", {})
    if domain.get("enabled", False):
        output["domain_shift"] = split_domain_shift_matches(
            manifest["matches"], random_seed=int(config.get("random_seed", 42))
        )
    output_path = args.output or Path(config.get("output_path", "data/processed/splits.json"))
    write_json(output_path, output)
    print(f"Wrote match-level splits: {output_path}")
    print("  " + ", ".join(f"{key}={value}" for key, value in result.counts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
