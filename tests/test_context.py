import pytest
from fastapi.testclient import TestClient

from backend.main import app, resolve
from backend.schemas import Event, Question


def event(id, start):
    return Event(event_id=id, video_id="test", start_time=start, end_time=start+3, gesture_type="foul_signal", status="provisional")


def test_never_answers_future_event():
    target, choices = resolve(Question(text="为什么", asked_at_video_time=5), [event("future", 10)])
    assert target is None and not choices


def test_question_before_new_event_stays_on_old_context():
    target, choices = resolve(Question(text="为什么", asked_at_video_time=12), [event("old", 10), event("new", 15)])
    assert target.event_id == "old" and not choices


def test_ambiguous_recent_events_require_selection():
    target, choices = resolve(Question(text="刚才", asked_at_video_time=22), [event("a", 10), event("b", 20)])
    assert target is None and [e.event_id for e in choices] == ["a", "b"]


def test_explicit_selection_does_not_bypass_time():
    target, _ = resolve(Question(text="为什么", current_event_id="future", asked_at_video_time=5), [event("future", 10)])
    assert target is None


def test_reversed_event_time_is_invalid():
    with pytest.raises(ValueError):
        Event(event_id="bad", video_id="test", start_time=10, end_time=2, gesture_type="unknown", status="rejected")


def test_wrong_ball_and_free_throw_answers_do_not_invent_context(monkeypatch):
    import backend.main as main
    monkeypatch.setattr(main, "_load_events", lambda _: [event("a", 10)])
    monkeypatch.setattr(main, "add_log", lambda *args, **kwargs: None)
    with TestClient(app) as client:
        response = client.post("/ask?video_id=test", json={"text": "谁的球", "asked_at_video_time": 12})
        assert response.status_code == 200
        assert "does not reliably confirm" in response.json()["text"]
        response = client.post("/ask?video_id=test", json={"text": "为什么罚球", "asked_at_video_time": 12})
        assert "cannot confirm" in response.json()["text"]


def test_media_and_events_reject_path_escape():
    with TestClient(app) as client:
        assert client.get("/videos/..invalid/events").status_code == 400
