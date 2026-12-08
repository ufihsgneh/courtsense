import csv
import io
import json
import os
import re
import tempfile
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI,File,HTTPException,UploadFile
from fastapi.responses import FileResponse,Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from .knowledge import RULES,retrieve
from .qa import answer_open,event_answer,intent
from .rules import explain_event
from .schemas import Answer,Event,InteractionLog,Question
from .store import add_log,export_logs,init_db
from . import speech
from .runtime import lightweight,profile
from .answer_bank import safe_event,precomputed_answer,bank_status,topic_rules
from .viewing import router as viewing_router, init_viewing

ROOT=Path(__file__).resolve().parents[1]
MEDIA=ROOT/'generated'/'media';MEDIA.mkdir(parents=True,exist_ok=True)
EVIDENCE=ROOT/'generated'/'evidence';EVIDENCE.mkdir(parents=True,exist_ok=True)
HLS=ROOT/'generated'/'hls';HLS.mkdir(parents=True,exist_ok=True)
GESTURE_CLIPS=ROOT/'generated'/'gesture-clips';GESTURE_CLIPS.mkdir(parents=True,exist_ok=True)


@asynccontextmanager
async def lifespan(app):
    init_db()
    init_viewing()
    if not lightweight() and os.environ.get('WARM_SPEECH')=='1':
        def warm():
            try:speech.load()
            except Exception:pass
        threading.Thread(target=warm,daemon=True).start()
    yield


class CompressAnalysis:
    def __init__(self,app):
        self.app=app;self.compressed=GZipMiddleware(app,minimum_size=1500,compresslevel=3)
    async def __call__(self,scope,receive,send):
        path=scope.get('path','')
        target=self.compressed if scope['type']=='http' and path.startswith(('/api/','/videos','/rules','/vendor/')) else self.app
        await target(scope,receive,send)

app=FastAPI(title='Courtside Basketball Replay',lifespan=lifespan)
app.add_middleware(CompressAnalysis)
app.include_router(viewing_router)


@app.middleware('http')
async def api_prefix(request,call_next):
    if request.scope['path'].startswith('/api/'):
        request.scope['path']=request.scope['path'][4:];request.scope['raw_path']=request.scope['path'].encode()
    return await call_next(request)


def identifier(value):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,150}',value):raise HTTPException(400,'Invalid video id')
    return value


def load_json(path,fallback):return json.loads(path.read_text()) if path.exists() else fallback


def _load_events(video_id):
    path=ROOT/'generated'/'events'/f'{identifier(video_id)}.events.json'
    return sorted([safe_event(Event.model_validate(e)) for e in load_json(path,[])],key=lambda e:e.start_time)


@app.get('/health')
def health():
    settings=speech.settings()
    return {'status':'ok','version':'4.2','profile':profile(),
        'visual_model':'precomputed video analysis' if lightweight() else 'Qwen3-VL-8B-Instruct',
        'answer_engine':'precomputed answers + deterministic rules' if lightweight() else 'full model mode',
        'answer_bank':bank_status(),'speech_model':'Whisper '+settings['name'],
        'speech_device':settings['device'],'speech_compute_type':settings['compute_type'],
        'speech_available':(settings['path']/'model.bin').exists(),
        'speech_loaded':speech.MODEL is not None,'speech_error':speech.ERROR,
        'gesture_engine':'precomputed reviewed referee actions',
        'gaze_engine':'MobileGaze + WebGazer, browser-side calibration',
        'person_engine':'precomputed YOLO11s-seg + BoT-SORT'}


@app.get('/videos')
def videos():
    result=[]
    for clip in load_json(ROOT/'generated'/'catalog.json',[]):
        vid=identifier(clip['video_id'])
        available=(MEDIA/f'{vid}.mp4').exists()
        if not available:
            result.append({**clip,'url':None,'available':False,'event_count':0,'analysis_status':'not_imported'})
            continue
        if (MEDIA/f'{vid}.mp4').exists():
            playlist=HLS/vid/'master.m3u8'
            result.append({**clip,'url':f'/hls/{vid}/master.m3u8' if playlist.exists() else f'/media/{vid}.mp4','available':True,'event_count':len(_load_events(vid)),
                'analysis_status':'complete' if (ROOT/'generated'/'events'/f'{vid}.events.json').exists() else 'pending'})
    return result


@app.get('/videos/{video_id}/events')
def events(video_id):
    return [{**e.model_dump(),'explanation':explain_event(e).model_dump(),
        'evidence_image':f'/evidence/{e.event_id}.jpg' if (EVIDENCE/f'{e.event_id}.jpg').exists() else None} for e in _load_events(video_id)]


@app.get('/videos/{video_id}/phases')
def phases(video_id):return load_json(ROOT/'generated'/'events'/f'{identifier(video_id)}.phases.json',[])


@app.get('/videos/{video_id}/clock')
def clock(video_id):return load_json(ROOT/'generated'/'analysis'/f'{identifier(video_id)}.clock.json',[])


@app.get('/videos/{video_id}/gestures')
def gestures(video_id):return load_json(ROOT/'generated'/'gestures'/f'{identifier(video_id)}.json',{'frames':[],'episodes':[]})


@app.get('/videos/{video_id}/people')
def people(video_id):return load_json(ROOT/'generated'/'people'/f'{identifier(video_id)}.json',{'frames':[],'review_version':0})


@app.get('/videos/{video_id}/people/manifest')
def people_manifest(video_id):
    path=ROOT/'generated'/'people-chunks'/identifier(video_id)/'manifest.json'
    if not path.exists():raise HTTPException(404,'Person chunks are not available')
    return load_json(path,{})


@app.get('/videos/{video_id}/people/chunks/{chunk_id}')
def people_chunk(video_id,chunk_id:int):
    if chunk_id<0:raise HTTPException(400,'Invalid chunk')
    path=ROOT/'generated'/'people-chunks'/identifier(video_id)/f'{chunk_id}.json'
    return load_json(path,{'frames':[]})


@app.get('/videos/{video_id}/events/{event_id}/explanation')
def explanation(video_id,event_id):
    event=next((e for e in _load_events(video_id) if e.event_id==event_id),None)
    if not event:raise HTTPException(404,'Event not found')
    return explain_event(event)


@app.get('/rules')
def rules():return list(RULES.values())


@app.get('/rules/{rule_id}')
def rule(rule_id:str):
    if rule_id not in RULES:raise HTTPException(404,'Rule not found')
    return RULES[rule_id]


def resolve(question,events):
    at=question.asked_at_video_time
    eligible=[e for e in events if at is not None and e.start_time<=at+.1]
    if question.current_event_id:
        return next((e for e in eligible if e.event_id==question.current_event_id),None),[]
    if not eligible:return None,[]
    active=[e for e in eligible if at<=e.end_time+6]
    if len(active)>1:
        same_clock=all(e.game_clock for e in active) and len({(e.period,e.game_clock) for e in active})==1
        if same_clock:return active[-1],[]
        return None,active[-3:]
    recent=[e for e in eligible if at-e.start_time<=25]
    if len(recent)>1:return None,recent[-3:]
    return eligible[-1],[]


@app.post('/ask')
def ask(question:Question,session_id:str='anonymous',video_id:str='')->Answer:
    items=_load_events(video_id);target,choices=resolve(question,items);at=question.asked_at_video_time or 0
    text=question.text.strip();kind=intent(text)
    init_db();add_log(session_id,video_id,question.mode,at,'ask',{'text':text,'intent':kind,'event_id':target.event_id if target else None,'focus_context':{k:v for k,v in (question.focus_context or {}).items() if k in ['clipId','time','eventId','personId','shot','selectionQuality','interactionMode']}})
    if choices:return Answer(event_id=None,intent=kind,text='Which call would you like to review?',needs_event_selection=True,candidates=choices)
    if not target and text.lower().strip().rstrip('?.') in ('why was that a foul','how many free throws','who has possession','what rule applies','show the referee signal','explain it simply'):
        return Answer(event_id=None,intent=kind,text='No call is associated with this moment. Choose a call marker or watch until an official signal appears.')
    if not target and kind!='open':
        if any(term in text for term in ['刚才','这一','这个','为什么犯规','谁的球']):
            return Answer(event_id=None,intent=kind,text='Choose a call in the timeline, and I can explain its reason, free throws and possession.',suggestions=['What is a shooting foul?','How do blocking and charging differ?'])
    siblings=[e for e in items if target and abs(e.start_time-target.start_time)<2 and e.event_id!=target.event_id]
    if lightweight():
        body,engine=precomputed_answer(text,target,at,siblings)
    elif target and target.facts and kind!='open':
        body=event_answer(target,text,at,siblings);engine='event_rules'
    elif target and not target.facts and kind in ('possession','free_throws'):
        body='The available record does not reliably confirm possession.' if kind=='possession' else 'The available record cannot confirm why this play receives free throws.';engine='event_rules'
    else:body,engine=answer_open(text,target,at,question.conversation)
    selected_rules=([RULES[explain_event(target).rule_id]] if target else topic_rules(text) or [RULES['stoppage']]) if lightweight() else retrieve(text,target.rule_id if target else None)
    if lightweight() and engine in ('precomputed_rule_bank','rule_library'):
        selected_rules=topic_rules(text) or [RULES['stoppage']]
    selected=selected_rules[0]
    sources=[{'label':selected['title']+' · rule reference','url':selected['url']}]
    if engine=='fixed_question_help':sources=[]
    if target and target.record_url:sources.insert(0,{'label':f'Period {target.period} {target.game_clock} match record','url':target.record_url})
    return Answer(event_id=target.event_id if target else None,intent=kind,text=body,
        animation=selected['animation'] if kind=='animation' else None,sources=sources,model_used=engine,
        suggestions=['Why free throws?','Who has possession?','Show the referee signal'] if target else ['What is traveling?','What is a technical foul?'])


@app.post('/transcribe')
def transcribe(audio:UploadFile=File(...)):
    data=audio.file.read(12*1024*1024+1)
    if len(data)>12*1024*1024:raise HTTPException(413,'Recording is too long. Ask a shorter question.')
    filename=None
    try:
        with tempfile.NamedTemporaryFile(suffix='.webm',delete=False) as file:file.write(data);filename=file.name
        result=speech.transcribe(filename)
        if not result['text']:return {'text':'','elapsed_ms':result['elapsed_ms'],'message':'Speech was not recognized. Try again.'}
        return {'text':result['text'],'elapsed_ms':result['elapsed_ms'],'model':result['model']}
    except speech.BusyError as exc:raise HTTPException(503,'Speech recognition is busy. Try again shortly.',headers={'Retry-After':'3'}) from exc
    except Exception as exc:raise HTTPException(503,'Speech recognition is temporarily unavailable. Try again.') from exc
    finally:
        if filename:os.unlink(filename)


@app.post('/logs')
def log(log:InteractionLog):
    init_db();add_log(log.session_id,log.video_id,log.mode,log.video_time,log.action,log.payload);return {'received':True}


@app.post('/feedback/{event_id}')
def feedback(event_id:str,log:InteractionLog):
    init_db();add_log(log.session_id,log.video_id,log.mode,log.video_time,'recognition_feedback',{**log.payload,'event_id':event_id})
    return {'received':True,'message':'Feedback recorded'}


@app.get('/logs/export')
def export(format:str='json'):
    init_db();rows=export_logs()
    if format!='csv':return rows
    stream=io.StringIO();keys=list(rows[0]) if rows else ['session_id','video_id','interaction_mode','video_time','action']
    writer=csv.DictWriter(stream,fieldnames=keys);writer.writeheader();writer.writerows(rows)
    return Response('\ufeff'+stream.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="courtside-interactions.csv"'})


app.mount('/media',StaticFiles(directory=MEDIA),name='media')
app.mount('/evidence',StaticFiles(directory=EVIDENCE),name='evidence')
app.mount('/hls',StaticFiles(directory=HLS),name='hls')
app.mount('/gesture-clips',StaticFiles(directory=GESTURE_CLIPS),name='gesture-clips')
dist=ROOT/'frontend'/'dist'
if (dist/'assets').exists():app.mount('/assets',StaticFiles(directory=dist/'assets'),name='assets')
if (dist/'vendor').exists():app.mount('/vendor',StaticFiles(directory=dist/'vendor'),name='vendor')


@app.get('/')
def index():return FileResponse(dist/'index.html') if (dist/'index.html').exists() else {'status':'frontend building'}
