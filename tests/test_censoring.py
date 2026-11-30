from pitchprob.data.censoring import ActionBoundary, future_window_indices


def test_future_window_stops_at_half_time_and_period_changes():
    rows = [
        ActionBoundary(1, 1),
        ActionBoundary(1, 1),
        ActionBoundary(1, 1, "Half End"),
        ActionBoundary(1, 2),
        ActionBoundary(1, 2),
    ]
    assert future_window_indices(rows, 0, 10) == [1]
    assert future_window_indices(rows, 3, 10) == [4]


def test_future_window_stops_at_match_boundary():
    rows = [ActionBoundary(1, 2), ActionBoundary(2, 1)]
    assert future_window_indices(rows, 0, 5) == []


def test_future_window_stops_at_full_time_marker():
    rows = [ActionBoundary(1, 2), ActionBoundary(1, 2, "Full Time"), ActionBoundary(1, 2)]
    assert future_window_indices(rows, 0, 5) == []
