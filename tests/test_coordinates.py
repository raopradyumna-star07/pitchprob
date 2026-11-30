import math

from pitchprob.data.coordinates import goal_angle, normalize_coordinate


def test_coordinate_mirroring_and_invalid_guards():
    assert normalize_coordinate(20, 10, mirror=True) == (100.0, 70.0)
    assert normalize_coordinate(None, 2) is None
    assert normalize_coordinate(121, 40) is None
    assert normalize_coordinate(float("nan"), 40) is None


def test_goal_angle_is_stable_and_handles_zero_vector():
    angle = goal_angle(100, 40)
    assert angle is not None and 0 < angle < math.pi
    assert goal_angle(120, 36) is None
    assert goal_angle(None, 40) is None
