"""PitchProb coordinate conventions and guarded geometry helpers."""

from __future__ import annotations

import math
from typing import TypeAlias

Coordinate: TypeAlias = tuple[float, float]
PITCH_LENGTH = 120.0
PITCH_WIDTH = 80.0
GOAL_CENTER: Coordinate = (120.0, 40.0)


def normalize_coordinate(
    x: float | None, y: float | None, *, mirror: bool = False
) -> Coordinate | None:
    """Validate a StatsBomb-style 120x80 coordinate and optionally mirror it.

    Missing, non-finite, or out-of-range values return ``None``. The caller supplies
    ``mirror=True`` when the possession attacks toward the opposite goal.
    """
    if x is None or y is None:
        return None
    try:
        x_value, y_value = float(x), float(y)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(x_value) or not math.isfinite(y_value):
        return None
    if not (0.0 <= x_value <= PITCH_LENGTH and 0.0 <= y_value <= PITCH_WIDTH):
        return None
    return (PITCH_LENGTH - x_value, PITCH_WIDTH - y_value) if mirror else (x_value, y_value)


def goal_angle(x: float | None, y: float | None) -> float | None:
    """Return the unsigned angle (radians) subtended by the goal mouth.

    The two goalposts are assumed to be at y=36 and y=44 on the 120x80 pitch.
    A location exactly on a post (zero vector) or invalid coordinates returns None.
    """
    point = normalize_coordinate(x, y)
    if point is None:
        return None
    px, py = point
    left = (PITCH_LENGTH - px, 36.0 - py)
    right = (PITCH_LENGTH - px, 44.0 - py)
    left_norm = math.hypot(*left)
    right_norm = math.hypot(*right)
    if left_norm == 0.0 or right_norm == 0.0:
        return None
    cross = left[0] * right[1] - left[1] * right[0]
    dot = left[0] * right[0] + left[1] * right[1]
    return abs(math.atan2(cross, dot))
