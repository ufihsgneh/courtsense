from pipeline.clock_context import intervals


def phases(values):
    return intervals([{"time": i, "clock_seconds": value} for i, value in enumerate(values)], len(values))


def test_countdown_is_live_play():
    result = phases([360, 359, 358, 357])
    assert result[-1]["phase"] == "live_play"
    assert not any(p["phase"] == "dead_ball" for p in result)


def test_repeated_clock_requires_three_observations():
    assert not any(p["phase"] == "dead_ball" for p in phases([360, 360]))
    result = phases([360, 360, 360, 360, 359])
    assert next(p for p in result if p["phase"] == "dead_ball")["start_time"] == 2
    assert result[-1]["phase"] == "live_play"


def test_missing_readings_do_not_imply_stoppage():
    assert all(p["phase"] == "unknown" for p in phases([None, None, None, None]))


def test_backward_or_large_clock_jump_is_unknown():
    assert phases([340, 360])[-1]["phase"] == "unknown"
    assert phases([360, 320])[-1]["phase"] == "unknown"
