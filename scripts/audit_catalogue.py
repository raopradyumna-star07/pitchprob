"""Audit a local StatsBomb Open Data catalogue."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from pitchprob.data.catalogue_audit import audit_statsbomb_catalogue
from pitchprob.data.cli import configure_logging, write_json

LOGGER = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root", type=Path, nargs="?", help="StatsBomb Open Data directory (overrides config)"
    )
    parser.add_argument("--config", type=Path, default=Path("configs/data.yaml"))
    parser.add_argument(
        "--json", dest="report", type=Path, help="Write the full report to this JSON file"
    )
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    configure_logging(args.verbose)
    from pitchprob.data.cli import load_yaml

    data_config = load_yaml(args.config)
    audit_root = args.root or Path(data_config.get("statsbomb_root", "data/raw/statsbomb"))
    audit = audit_statsbomb_catalogue(audit_root)
    complete = sum(row.complete for row in audit.seasons)
    print(f"StatsBomb catalogue: {audit.root}")
    print(f"Competitions/seasons: {audit.competition_count} / {len(audit.seasons)}")
    print(f"Match files: {audit.match_file_count}; event files: {audit.event_file_count}")
    print(f"Matches: {audit.total_matches}; events: {audit.total_events}")
    print(f"Complete competition-seasons: {complete}/{len(audit.seasons)}")
    for row in audit.seasons:
        status = "complete" if row.complete else "INCOMPLETE"
        print(
            f"  [{status}] {row.competition_name} / {row.season_name}: {row.match_count} matches, {row.event_count} events"
        )
        if not row.match_file_exists:
            print(f"    missing match file: {row.match_file}")
        if row.missing_event_match_ids:
            print(f"    missing/unreadable events for match IDs: {row.missing_event_match_ids}")
        if row.empty_event_match_ids:
            print(f"    empty event feeds for match IDs: {row.empty_event_match_ids}")
        if row.duplicate_match_ids:
            print(f"    duplicate match IDs: {row.duplicate_match_ids}")
        if row.duplicate_event_ids:
            print(f"    duplicate event IDs: {row.duplicate_event_ids}")
    if audit.malformed_files:
        print(f"Malformed/unreadable JSON records: {len(audit.malformed_files)}")
        for item in audit.malformed_files:
            print(f"  {item['path']}: {item['error']}")
    if args.report:
        write_json(args.report, audit.to_dict())
        LOGGER.info("Wrote audit report to %s", args.report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
