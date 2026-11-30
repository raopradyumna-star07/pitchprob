"""Reusable action-window boundaries that never cross match periods."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ActionBoundary:
    match_id: int | str
    period_id: int
    event_type: str | None = None


_STOP_TYPES = {"half end", "half-time", "halftime", "full time", "full-time", "match end"}


def future_window_indices(
    actions: Sequence[ActionBoundary],
    start: int,
    window_size: int,
) -> list[int]:
    """Return valid future row indices within one match and period.

    The start row is excluded. A match/period transition or an explicit half/full-time
    marker censors the window. This function is a boundary primitive, not a VAEP label.
    """
    if window_size < 0:
        raise ValueError("window_size must be non-negative")
    if start < 0 or start >= len(actions):
        raise IndexError(f"start index {start} is outside {len(actions)} actions")
    origin = actions[start]
    selected: list[int] = []
    for index in range(start + 1, min(len(actions), start + 1 + window_size)):
        candidate = actions[index]
        if candidate.match_id != origin.match_id or candidate.period_id != origin.period_id:
            break
        if (candidate.event_type or "").casefold() in _STOP_TYPES:
            break
        selected.append(index)
    return selected
