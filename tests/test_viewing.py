from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from backend import store,viewing
from backend.main import app

@pytest.fixture
def db(tmp_path,monkeypatch):
    monkeypatch.setattr(store,'_db',tmp_path/'metrics.sqlite3')
    monkeypatch.setenv('COURTSENSE_ANALYTICS_KEY','research-test-key')
    viewing.init_viewing()
    return tmp_path

def interval(i=0,user='user-0001',session='session-0001',**kwargs):
    return viewing.ViewingInterval(interval_id=f'{session}-interval-{i}',user_id=user,participant_id='P01',session_id=session,video_id='video-01',viewing_mode='plain_video',explanation_mode='timing_aware',sequence=i,client_start='2026-11-26T00:00:00+00:00',client_end='2026-11-26T00:00:01+00:00',elapsed_ms=1000,visible_ms=1000,playback_ms=900,media_start=i,media_end=i+.9,playback_rate=1,reason='heartbeat',**kwargs)

def test_duplicate_retry_is_idempotent(db):
    a=interval();viewing.save_intervals([a]);viewing.save_intervals([a]);rows=viewing.summarize(viewing.read_intervals());assert len(rows)==1;assert rows[0]['plain_video_playback_seconds']==.9

def test_many_viewers_are_isolated_under_concurrent_writes(db):
    def worker(i):
        items=[interval(j,user=f'user-{i:04}',session=f'session-{i:04}') for j in range(15)]
        viewing.save_intervals(items);viewing.save_intervals(items)
    with ThreadPoolExecutor(max_workers=12) as pool:list(pool.map(worker,range(20)))
    rows=viewing.summarize(viewing.read_intervals());assert len(rows)==20
    assert len(viewing.read_intervals())==300
    assert all(r['plain_video_playback_seconds']==13.5 for r in rows)

def test_modes_and_paused_exposure_remain_separate(db):
    a=interval();b=interval(1).model_copy(update={'viewing_mode':'court_guide','playback_ms':0})
    c=interval(2).model_copy(update={'viewing_mode':'court_guide','explanation_mode':'instant_full'})
    viewing.save_intervals([a,b,c]);r=viewing.summarize(viewing.read_intervals())[0]
    assert r['plain_video_playback_seconds']==.9;assert r['court_guide_visible_seconds']==2;assert r['court_guide_instant_playback_seconds']==.9

def test_session_identity_conflict_rolls_back_batch(db):
    viewing.save_intervals([interval()])
    with pytest.raises(Exception):viewing.save_intervals([interval(1),interval(2,user='different-user')])
    assert len(viewing.read_intervals())==1

def test_impossible_durations_are_rejected(db):
    with pytest.raises(ValidationError):viewing.ViewingInterval.model_validate(interval().model_dump()|{'playback_ms':1200})
    with pytest.raises(ValidationError):viewing.ViewingInterval.model_validate(interval().model_dump()|{'elapsed_ms':float('nan')})

def test_export_requires_key_and_api_prefix_works(db):
    with TestClient(app) as client:
        a=interval().model_dump(mode='json')
        assert client.post('/api/analytics/viewing/intervals',json={'intervals':[a]}).status_code==200
        assert client.get('/api/analytics/viewing/summary').status_code==401
        headers={'X-Analytics-Key':'research-test-key'}
        summary=client.get('/api/analytics/viewing/summary',headers=headers)
        assert summary.status_code==200;assert summary.json()['rows'][0]['plain_video_playback_seconds']==.9
        assert client.get('/api/analytics/viewing/summary?participant=missing',headers=headers).json()['rows']==[]
        response=client.get('/api/analytics/viewing/export?kind=raw',headers=headers)
        assert 'text/csv' in response.headers['content-type'];assert 'interval_id' in response.text

def test_same_user_tabs_stay_separate_and_ids_do_not_merge(db):
    viewing.save_intervals([interval(),interval(session='another-session')]);assert len(viewing.summarize(viewing.read_intervals()))==2
