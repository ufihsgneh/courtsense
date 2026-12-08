from backend.rules import explain_event
from backend.schemas import Event


def make(**kwargs):
    base = dict(
        event_id="e1", video_id="v1", start_time=1, end_time=2,
        gesture_type="blocking", status="provisional",
    )
    base.update(kwargs)
    return Event(**base)


def test_provisional_event_has_no_consequence():
    exp = explain_event(make())
    assert exp.consequence is None
    assert exp.headline.startswith("Possible ")


def test_confirmed_blocking_without_context_lists_limitation():
    exp = explain_event(make(status="confirmed"))
    assert exp.consequence is None
    assert any("exact free-throw" in s for s in exp.limitations)


def test_control_foul_gets_general_consequence():
    exp = explain_event(make(gesture_type="player_control_foul", status="confirmed"))
    assert exp.consequence
