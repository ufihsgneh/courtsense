"""Finite, evidence-grounded answers compiled offline. No model/network imports."""
import hashlib
import json
import re
from pathlib import Path
from .knowledge import RULES,retrieve
from .qa import event_answer,intent
from .rules import explain_event
from .schemas import Event
from .runtime import ROOT

VERSION = 1
QUESTIONS = {'why_foul':'Why was that a foul?', 'free_throws':'How many free throws?',
    'possession':'Who has possession?', 'rule':'What rule applies?',
    'signal':'Show the referee signal.', 'simple':'Explain it simply.'}


def safe_event(event):
    # An explicit unresolved review supersedes a stale classifier label.
    if event.rule_id == 'unknown':
        return event.model_copy(update={'gesture_type':'foul_signal'})
    return event


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def rules_digest():
    return digest(RULES)


def signature(event,siblings):
    return digest({'event':safe_event(event).model_dump(mode='json'),
                   'siblings':[safe_event(e).model_dump(mode='json') for e in siblings]})


def compile_event(event,siblings):
    e = safe_event(event);siblings=[safe_event(x) for x in siblings]
    resume=e.facts.get('resume_time')
    before = min(e.start_time,float(resume)-.001) if resume is not None else e.start_time
    after = max(e.start_time,float(resume)) if resume is not None else e.start_time
    return {'event_hash':signature(e,siblings),'resume_time':resume,
            'answers':{stage:{kind:event_answer(e,q,at,siblings) for kind,q in QUESTIONS.items()}
                       for stage,at in [('before_resume',before),('after_resume',after)]},
            'explanation':explain_event(e).model_dump(mode='json')}


def library_path(video_id):
    # Caller IDs have already passed the API identifier validator.
    return ROOT/'generated'/'answers'/f'{video_id}.answers.json'


def generate_library(root=ROOT):
    root=Path(root);out=root/'generated'/'answers';out.mkdir(parents=True,exist_ok=True)
    clips=json.loads((root/'generated'/'catalog.json').read_text())
    manifest={'schema_version':VERSION,'rules_hash':rules_digest(),'videos':[],
              'fixed_question_count':len(QUESTIONS),'event_count':0,'answer_count':0}
    for clip in clips:
        vid=clip['video_id'];source=root/'generated'/'events'/f'{vid}.events.json'
        events=[safe_event(Event.model_validate(e)) for e in json.loads(source.read_text())] if source.exists() else []
        events.sort(key=lambda e:e.start_time)
        entries={}
        for e in events:
            siblings=[s for s in events if s.event_id!=e.event_id and abs(s.start_time-e.start_time)<2]
            entries[e.event_id]=compile_event(e,siblings)
        data={'schema_version':VERSION,'video_id':vid,'rules_hash':rules_digest(),
              'source_hash':hashlib.sha256(source.read_bytes()).hexdigest() if source.exists() else None,'events':entries}
        path=out/f'{vid}.answers.json';temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2));temporary.replace(path)
        manifest['videos'].append({'video_id':vid,'event_count':len(entries),'file':path.name})
        manifest['event_count']+=len(entries);manifest['answer_count']+=len(entries)*len(QUESTIONS)*2
    general={k:{'title':r['title'],'text':f'{r["summary"]} {r["detail"]} General impact: {r["penalty"]}','url':r['url']} for k,r in RULES.items()}
    (out/'rules.answers.json').write_text(json.dumps({'schema_version':VERSION,'rules_hash':rules_digest(),'rules':general},ensure_ascii=False,indent=2))
    manifest['general_rule_count']=len(general)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest


def topic_rules(question):
    text=question.lower()
    scored=[]
    for rule in RULES.values():
        score=sum(bool(re.search(r'(?<!\w)'+re.escape(term.lower())+r'(?!\w)',text)) for term in [*rule['keywords'],rule['title'].split(' (')[0],rule['id'].replace('_',' ')])
        if score:scored.append((score,rule['id'],rule))
    return [r for _,_,r in sorted(scored,key=lambda row:(row[0],row[1]),reverse=True)]


def precomputed_answer(question,event,at,siblings=()):
    kind=intent(question)
    normalized=question.lower().strip().rstrip('?.!')
    aliases={'explain this call','why foul','why was this a foul','why the foul','why free throws','free throws','whose ball','who gets the ball','which rule applies','show the signal','explain simply','simpler','为什么犯规','为什么这样判','为什么罚球','几次罚球','谁的球','球权','什么规则','规则是什么','裁判手势','什么手势','简单一点','没听懂'}
    fixed=normalized in {q.lower().rstrip('?.!') for q in QUESTIONS.values()} or normalized in aliases
    if event and not fixed:return precomputed_answer(question,None,at)
    if event and not event.facts and kind in ('possession','free_throws'):
        return ('The available record does not reliably confirm possession.' if kind=='possession' else 'The available record cannot confirm why this play receives free throws.'),'deterministic_event_rules'
    if event:
        event=safe_event(event);siblings=[safe_event(s) for s in siblings]
        try:
            data=json.loads(library_path(event.video_id).read_text());entry=data['events'][event.event_id]
            if data['schema_version']!=VERSION or data['rules_hash']!=rules_digest() or entry['event_hash']!=signature(event,siblings):
                raise ValueError('Stale answer bank')
            resume=entry['resume_time'];stage='before_resume' if resume is not None and at<float(resume) else 'after_resume'
            return entry['answers'][stage][kind],'precomputed_event_bank'
        except (OSError,ValueError,KeyError,TypeError):
            # New or changed data still receives deterministic rules, never an online model call.
            return event_answer(event,question,at,list(siblings)),'deterministic_event_rules'
    matches=topic_rules(question)
    if not matches:
        return 'Ask one of the listed questions about a call, or name a rule such as traveling, blocking or the team-foul penalty.','fixed_question_help'
    rule=matches[0]
    try:
        data=json.loads((ROOT/'generated'/'answers'/'rules.answers.json').read_text())
        if data['rules_hash']==rules_digest():return data['rules'][rule['id']]['text'],'precomputed_rule_bank'
    except (OSError,ValueError,KeyError,TypeError):pass
    return f'{rule["summary"]} {rule["detail"]} General impact: {rule["penalty"]}','rule_library'


def bank_status():
    try:
        manifest=json.loads((ROOT/'generated'/'answers'/'manifest.json').read_text())
        catalog=json.loads((ROOT/'generated'/'catalog.json').read_text())
        stale=[]
        if {v['video_id'] for v in catalog}!={v['video_id'] for v in manifest['videos']}:stale.append('catalog_changed')
        for item in manifest['videos']:
            vid=item['video_id'];source=ROOT/'generated'/'events'/f'{vid}.events.json'
            data=json.loads(library_path(vid).read_text())
            expected=hashlib.sha256(source.read_bytes()).hexdigest() if source.exists() else None
            if data['source_hash']!=expected or data['rules_hash']!=rules_digest():stale.append(vid)
        return {'ready':not stale and manifest['rules_hash']==rules_digest(),'videos':len(manifest['videos']),
                'events':manifest['event_count'],'prepared_answers':manifest['answer_count'],'stale_videos':stale}
    except (OSError,ValueError,KeyError,TypeError):return {'ready':False,'reason':'Run python tools/build_answer_library.py'}
