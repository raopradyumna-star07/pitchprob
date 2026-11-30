"""Turn an audit JSON report into an explicit dataset manifest."""

from __future__ import annotations

import argparse
from pathlib import Path

from pitchprob.data.catalogue_audit import catalogue_audit_from_dict
from pitchprob.data.cli import configure_logging, load_yaml, read_json, write_json
from pitchprob.data.manifest import build_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, default=Path("data/processed/catalogue_audit.json"))
    parser.add_argument("--config", type=Path, default=Path("configs/data.yaml"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    configure_logging(args.verbose)
    data_config = load_yaml(args.config)
    audit = catalogue_audit_from_dict(read_json(args.audit))
    manifest = build_manifest(audit, data_config)
    output = args.output or Path(
        data_config.get("manifest_path", "data/processed/dataset_manifest.json")
    )
    write_json(output, manifest.to_dict())
    print(f"Manifest: {output} ({len(manifest.matches)} matches; mode={manifest.fallback_mode})")
    for competition in manifest.selected_competitions:
        print(
            f"  {competition['dataset_role']}: {competition['competition_name']} ({competition['match_count']} matches)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
