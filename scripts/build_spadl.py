"""Convert complete manifest matches to canonical SPADL CSV files."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from pitchprob.data.cli import configure_logging, load_yaml, read_json
from pitchprob.data.spadl_pipeline import convert_match_to_csv

LOGGER = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest", type=Path, default=Path("data/processed/dataset_manifest.json")
    )
    parser.add_argument("--config", type=Path, default=Path("configs/data.yaml"))
    parser.add_argument("--limit", type=int, help="Optional deterministic cap for a dry run")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    configure_logging(args.verbose)
    config = load_yaml(args.config)
    manifest = read_json(args.manifest)
    rows = [row for row in manifest["matches"] if row.get("complete")]
    rows.sort(
        key=lambda row: (
            row["competition_id"],
            row["season_id"],
            row.get("match_date") or "",
            row["match_id"],
        )
    )
    if args.limit is not None:
        if args.limit < 1:
            parser.error("--limit must be positive")
        rows = rows[: args.limit]
    root = Path(config["statsbomb_root"])
    output_root = Path(config.get("spadl_output", "data/processed/spadl"))
    converted = 0
    for row in rows:
        output = (
            output_root
            / str(row["competition_id"])
            / str(row["season_id"])
            / f"{row['match_id']}.csv"
        )
        convert_match_to_csv(
            root,
            int(row["match_id"]),
            int(row["competition_id"]),
            int(row["season_id"]),
            output,
            xy_fidelity_version=config.get("xy_fidelity_version"),
            shot_fidelity_version=config.get("shot_fidelity_version"),
        )
        converted += 1
        LOGGER.info("Converted match %s to %s", row["match_id"], output)
    print(f"Converted {converted} matches to {output_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
