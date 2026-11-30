"""Utilities for auditing a source data catalogue."""

from pathlib import Path
from typing import Iterable


def find_files(root: str | Path, patterns: Iterable[str] = ("*",)) -> list[Path]:
    """Return sorted files under *root* matching any glob pattern.

    This is a lightweight starting point; dataset-specific schema and integrity checks
    can be added once the source catalogue is selected.
    """
    root = Path(root)
    if not root.exists():
        raise FileNotFoundError(f"Catalogue path does not exist: {root}")
    return sorted({path for pattern in patterns for path in root.rglob(pattern) if path.is_file()})


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Root directory of the source catalogue")
    args = parser.parse_args()
    for file_path in find_files(args.root):
        print(file_path)
