"""Entry points for converting event data to SPADL actions.

The concrete provider, schema, and coordinate conventions should be selected before
implementing conversion logic.
"""

from pathlib import Path


def convert_to_spadl(input_path: str | Path, output_path: str | Path) -> None:
    """Convert a source event file to SPADL format.

    Raises:
        NotImplementedError: conversion is dataset-specific and has not been configured.
    """
    raise NotImplementedError(
        "Select a source provider and define its schema before implementing SPADL conversion."
    )
