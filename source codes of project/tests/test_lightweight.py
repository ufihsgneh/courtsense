import json
import sys
from pathlib import Path
from fastapi.testclient import TestClient
import pytest
from backend import main,store,speech
from backend import answer_bank as bank
from backend.schemas import Event

@pytest.fixture
def environment(tmp_path,monkeypatch):
    monkeypatch.setenv('COURTSENSE_PROFILE','lightweight')
    monkeypatch.setenv('COURTSENSE_ANALYTICS_KEY','lightweight-test-only')
    monkeypatch.setattr(store,'_db',tmp_path/'research.sqlite3')
    monkeypatch.setattr(bank,'ROOT',tmp_path)
    generated=tmp_path/'generated';(generated/'events').mkdir(parents=True)
    e=Event(event_id='call',video_id='video-01',start_time=10,end_time=12,gesture_type='shooting_foul',rule_id='shooting',status='confirmed',facts={'free_throws':2,'next_possession':'Red','resume_time':20})
    (generated/'catalog.json').write_text(json.dumps([{'video_id':'video-01'}]))
    (generated/'events'/'video-01.events.json').write_text(json.dumps([e.model_dump()]))
    bank.generate_library(tmp_path)
    return e

def test_prepared_answers_never_leak_future_possession(environment):
    before,engine=bank.precomputed_answer('Who has possession?',environment,11)
    after,_=bank.precomputed_answer('Who has possession?',environment,20)
    assert engine=='precomputed_event_bank'
    assert 'Red regain' not in before and 'Red regain' in after

def test_stale_answer_bank_uses_current_facts_without_network(environment,monkeypatch):
    import urllib.request
    monkeypatch.setattr(urllib.request,'urlopen',lambda *a,**k:pytest.fail('No network inference allowed'))
    changed=environment.model_copy(update={'facts':{'free_throws':3}})
    body,engine=bank.precomputed_answer('How many free throws?',changed,11)
    assert 'awarded 3' in body and engine=='deterministic_event_rules'

def test_source_change_marks_bank_stale(environment):
    assert bank.bank_status()['ready']
    p=bank.ROOT/'generated'/'events'/'video-01.events.json';p.write_text('[]')
    assert not bank.bank_status()['ready']

def test_unresolved_review_does_not_reuse_old_classification(environment):
    stale=environment.model_copy(update={'gesture_type':'out_of_bounds','rule_id':'unknown','facts':{'signal_label':'Raised arm'}})
    safe=bank.safe_event(stale)
    assert safe.gesture_type=='foul_signal'
    text,_=bank.precomputed_answer('What rule applies?',stale,11)
    assert 'does not establish an exact foul type' in text

def test_startup_does_not_load_speech_even_with_old_warm_flag(environment,monkeypatch):
    monkeypatch.setenv('WARM_SPEECH','1')
    monkeypatch.setattr(speech,'load',lambda:pytest.fail('Startup must not load ASR'))
    with TestClient(main.app) as client:
        h=client.get('/health').json()
        assert h['profile']=='lightweight' and h['speech_device']=='cpu'
        assert h['speech_model']=='Whisper small' and h['speech_compute_type']=='int8'

def test_api_fixed_and_general_answers_never_call_model(environment,monkeypatch):
    import urllib.request
    monkeypatch.setattr(urllib.request,'urlopen',lambda *a,**k:pytest.fail('No network inference allowed'))
    monkeypatch.setattr(main,'_load_events',lambda _:[environment])
    with TestClient(main.app) as client:
        for question in bank.QUESTIONS.values():
            r=client.post('/api/ask?video_id=video-01',json={'text':question,'current_event_id':'call','asked_at_video_time':11})
            assert r.status_code==200
            assert r.json()['model_used']=='precomputed_event_bank'
        r=client.post('/api/ask?video_id=video-01',json={'text':'Who has possession?','asked_at_video_time':0})
        assert r.json()['event_id'] is None
    from backend.qa import answer_open
    text,engine=answer_open('What is traveling?',None,0,[])
    assert engine=='precomputed_rule_bank' and 'pivot' in text.lower()

def test_settings_cannot_accidentally_enable_gpu_in_lightweight(environment,monkeypatch):
    monkeypatch.setenv('SPEECH_DEVICE','cuda');monkeypatch.setenv('SPEECH_GPU','4')
    config=speech.settings()
    assert config['device']=='cpu' and config['name']=='small'

def test_bounded_speech_queue_returns_busy_without_loading(environment,monkeypatch):
    monkeypatch.setattr(speech,'load',lambda:pytest.fail('Busy request must not load a model'))
    assert speech.SLOTS.acquire(False);assert speech.SLOTS.acquire(False)
    try:
        with pytest.raises(speech.BusyError):speech.transcribe('unused.wav')
        with TestClient(main.app) as client:
            r=client.post('/api/transcribe',files={'audio':('question.webm',b'fake','audio/webm')})
            assert r.status_code==503 and r.headers['retry-after']=='3'
    finally:speech.SLOTS.release();speech.SLOTS.release()

def test_unknown_general_request_does_not_default_to_shooting_foul(environment):
    body,engine=bank.precomputed_answer('Tell me something',None,0)
    assert engine=='fixed_question_help' and 'Ask one of the listed questions' in body


def test_cpu_model_load_ignores_legacy_gpu_index(environment,monkeypatch):
    from types import SimpleNamespace
    captured={}
    def fake_model(path,**kwargs):captured.update(kwargs);return object()
    monkeypatch.setenv('SPEECH_GPU','4')
    monkeypatch.setattr(speech,'MODEL',None)
    monkeypatch.setitem(sys.modules,'faster_whisper',SimpleNamespace(WhisperModel=fake_model))
    speech.load()
    assert captured['device']=='cpu' and captured['device_index']==0
    assert captured['compute_type']=='int8' and captured['cpu_threads']==2


def test_unsupported_question_with_an_event_does_not_invent_a_general_chat_answer(environment):
    text,engine=bank.precomputed_answer('Can you book a restaurant?',environment,11)
    assert engine=='fixed_question_help'

def test_named_rule_request_is_not_replaced_with_the_current_call(environment):
    text,engine=bank.precomputed_answer('What is traveling?',environment,11)
    assert engine=='precomputed_rule_bank' and 'pivot' in text.lower()
