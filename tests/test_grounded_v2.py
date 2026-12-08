"""Grounding invariants use synthetic fixtures, never mutable replay assets."""
from backend.schemas import Event,Question
from backend.main import resolve
from backend.qa import event_answer
from backend.rules import explain_event
from backend.knowledge import RULES

def call(kind='shooting_foul',**kwargs):
 base=dict(event_id='call',video_id='test',start_time=10,end_time=14,gesture_type=kind,status='provisional',facts={})
 base.update(kwargs)
 return Event(**base)

def test_unknown_free_throw_award_is_not_zero():
 e=call(facts={'free_throws':None})
 s=event_answer(e,'How many free throws?',11)
 assert 'does not establish' in s and 'No free throws' not in s

def test_known_zero_award_is_preserved():
 assert 'No free throws' in event_answer(call(facts={'free_throws':0}),'How many free throws?',11)

def test_shooter_and_award_use_only_supplied_record():
 e=call(facts={'shooter':'Player A','free_throws':2})
 assert 'Player A is awarded 2' in event_answer(e,'How many free throws?',11)

def test_future_restart_not_leaked():
 e=call(facts={'free_throws':2,'next_possession':'Red','resume_time':20})
 assert 'Red regain' not in event_answer(e,'Who has possession?',11)
 assert 'Red regain' in event_answer(e,'Who has possession?',20)

def test_technical_not_attributed_to_loose_ball_foul():
 e=call('loose_ball_foul',facts={'free_throws':0})
 technical=call('technical_foul',facts={'free_throws':1})
 s=event_answer(e,'How many free throws?',11,[technical])
 assert 'loose-ball foul itself' in s and 'separate technical foul awards 1' in s

def test_double_technical_does_not_invent_single_team_shot():
 s=event_answer(call('double_technical'),'How many free throws?',11)
 assert 'does not create a one-player technical free throw' in s

def test_generic_signal_is_not_specific_contact_foul():
 e=call('foul_signal',facts={'signal_label':'Raised fist'})
 assert 'does not by itself establish' in explain_event(e).general_rule
 assert 'not established' in event_answer(e,'Why was that a foul?',11)
 assert 'does not establish an exact foul type' in event_answer(e,'What rule applies?',11)

def test_personal_foul_and_offensive_foul_not_both_charge():
 assert explain_event(call('personal_foul')).rule_id=='contact'
 assert explain_event(call('offensive_foul')).rule_id=='offensive'

def test_source_labels_are_honest():
 assert explain_event(call(facts={'free_throws':None},source='visual_signal')).source_label=='Clip observation'
 assert explain_event(call(facts={'commentary':'foul'},source='broadcast_commentary')).source_label=='Broadcast commentary'
 assert explain_event(call(facts={'free_throws':2},record_url='https://example.com/record')).source_label=='Match record'

def test_explicit_selection_cannot_reveal_future():
 e=call()
 assert resolve(Question(text='Who has possession?',current_event_id=e.event_id,asked_at_video_time=0),[e])[0] is None

def test_distinct_rule_ids_cover_common_confusions():
 keys=['shooting','blocking','charge','offensive','technical','travel','double_dribble','out_of_bounds','goaltending','basket_interference','bonus']
 assert len({RULES[k]['animation'] for k in keys})==len(keys)

def test_no_call_fixed_question_does_not_invent_shooting_foul(monkeypatch):
 from fastapi.testclient import TestClient
 import backend.main as main
 monkeypatch.setattr(main,'_load_events',lambda _:[])
 monkeypatch.setattr(main,'add_log',lambda *a,**k:None)
 with TestClient(main.app) as client:
  body=client.post('/ask?video_id=test',json={'text':'Why was that a foul?','asked_at_video_time':0}).json()
 assert body['event_id'] is None and 'No call is associated' in body['text']

def test_six_displayed_voice_questions_have_the_intended_backend_intents():
 from backend.qa import intent
 phrases={'Why was that a foul?':'why_foul','How many free throws?':'free_throws','Who has possession?':'possession','What rule applies?':'rule','Show the referee signal.':'signal','Explain it simply.':'simple'}
 assert {q:intent(q) for q in phrases}==phrases
