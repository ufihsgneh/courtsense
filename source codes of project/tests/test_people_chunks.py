import json
from pathlib import Path
from pipeline.chunk_people import chunk_data
from backend.schemas import Question,Event
from backend.qa import event_answer


def test_chunks_roundtrip_without_missing_or_duplicate_frames(tmp_path):
    frames=[{'time':time,'shot':1,'persons':[]}for time in [0,.033,4.999,5,9.999,10]]
    data={'video_id':'video-01','duration':11,'sample_fps':30,'frames':frames}
    manifest=chunk_data(data,tmp_path)
    assert manifest['chunks']==[0,1,2]
    restored=[]
    for i in manifest['chunks']:restored.extend(json.loads((tmp_path/'video-01'/f'{i}.json').read_text())['frames'])
    assert restored==frames


def test_gaze_context_does_not_establish_a_penalty():
    question=Question(text='How many free throws?',focus_context={'personId':'s1-p9','free_throws':3,'role':'fouling player'})
    event=Event(event_id='one',video_id='video-01',start_time=1,end_time=2,gesture_type='foul_signal',status='provisional',facts={},rule_id='unknown')
    answer=event_answer(event,question.text,2)
    assert 'does not establish' in answer
    assert '3 free' not in answer
