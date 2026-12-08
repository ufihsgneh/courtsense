"""Run finite library checks with GPU/large-model imports and network inference forbidden."""
import importlib.abc,json,os,resource,statistics,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
os.environ['COURTSENSE_PROFILE']='lightweight'
os.environ['WARM_SPEECH']='1'  # Legacy setting must not defeat the lightweight default.
os.environ['COURTSENSE_ANALYTICS_KEY']='isolated-validation-only'
class RejectHeavy(importlib.abc.MetaPathFinder):
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in {'torch','transformers','ultralytics','cv2'}:
            raise RuntimeError('Heavy import forbidden: '+fullname)
sys.meta_path.insert(0,RejectHeavy())
import urllib.request
urllib.request.urlopen=lambda *a,**k:(_ for _ in ()).throw(RuntimeError('Network inference forbidden'))
from fastapi.testclient import TestClient
from backend import main,store,speech
from backend.answer_bank import QUESTIONS

def validate():
    rows=[];latencies=[]
    with tempfile.TemporaryDirectory() as temp:
        store._db=Path(temp)/'validation.sqlite3'
        start=time.perf_counter()
        with TestClient(main.app) as client:
            startup=time.perf_counter()-start
            health=client.get('/health').json()
            assert health['answer_bank']['ready'] and not health['speech_loaded']
            clips=client.get('/api/videos').json()
            for clip in clips:
                vid=clip['video_id'];events=client.get(f'/api/videos/{vid}/events').json()
                manifest=client.get(f'/api/videos/{vid}/people/manifest');assert manifest.status_code==200
                for e in events:
                    for q in QUESTIONS.values():
                        start=time.perf_counter();r=client.post(f'/api/ask?video_id={vid}',json={'text':q,'current_event_id':e['event_id'],'asked_at_video_time':e['start_time']});latencies.append((time.perf_counter()-start)*1000)
                        assert r.status_code==200 and r.json()['model_used']=='precomputed_event_bank',(vid,q,r.text)
                        rows.append({'video':vid,'event':e['event_id'],'question':q,'engine':r.json()['model_used']})
            assert speech.MODEL is None
    report={'profile':'lightweight','isolated_program_check':True,'videos':len(clips),'prepared_event_queries':len(rows),
            'startup_seconds':round(startup,4),'median_query_ms':round(statistics.median(latencies),3),
            'p95_query_ms':round(sorted(latencies)[int(len(latencies)*.95)],3),
            'max_rss_MiB':round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2),
            'heavy_modules_imported':sorted({'torch','transformers','ultralytics','cv2'}&set(sys.modules)),
            'speech_loaded':speech.MODEL is not None,'details':rows}
    path=ROOT/'generated'/'validation'/'lightweight-runtime-20261126.json';path.parent.mkdir(exist_ok=True);path.write_text(json.dumps(report,indent=2));print(json.dumps({k:v for k,v in report.items() if k!='details'},indent=2))
if __name__=='__main__':validate()
