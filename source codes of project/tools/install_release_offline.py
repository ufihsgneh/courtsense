"""Install the verified candidate and analysis without starting services."""
import json,shutil,subprocess,sys,time
from pathlib import Path
CANDIDATE=Path(__file__).resolve().parents[1];BASE=CANDIDATE.parent/'basketball-hai'
def git(*args,cwd=CANDIDATE):return subprocess.check_output(['git',*args],cwd=cwd,text=True).strip()
assert not git('status','--porcelain'),'Candidate has uncommitted changes'
assert not git('status','--porcelain',cwd=BASE),'Production checkout has uncommitted changes'
for root in [CANDIDATE,BASE]:
    result=json.loads(subprocess.check_output([sys.executable,str(root/'tools/service_control.py'),'status'],text=True)) if (root/'tools/service_control.py').exists() else {'running':False}
    assert not result['running'],'Stop project services before installation'
for path in (CANDIDATE/'generated/people').glob('video-*.json'):
    data=json.loads(path.read_text());assert data['tracking_version']==4 and data['timestamp_source'].startswith('ffprobe')
assert len(list((CANDIDATE/'generated/people').glob('video-*.json')))==11
backup=BASE/'generated/backups'/time.strftime('before-v4-%Y%m%d-%H%M%S');backup.mkdir(parents=True)
(backup/'release.json').write_text(json.dumps({'previous_commit':git('rev-parse','HEAD',cwd=BASE),'candidate_commit':git('rev-parse','HEAD'),'running':False},indent=2))
git('merge','--ff-only','feature/compact-gaze-replays',cwd=BASE)
for relative in ['generated/people','generated/people-chunks','generated/events','generated/gestures','frontend/dist','frontend/public/vendor/ort','frontend/public/vendor/gaze']:
    source=CANDIDATE/relative;destination=BASE/relative
    if destination.exists():
        saved=backup/relative;saved.parent.mkdir(parents=True,exist_ok=True);destination.rename(saved)
    destination.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(source,destination)
for name in ['v4-analysis-validation.json','v4-program-validation.json']:
    source=CANDIDATE/'generated'/name
    if source.exists():shutil.copy2(source,BASE/'generated'/name)
(BASE/'generated/service-state-v4.json').write_text(json.dumps({'running':False,'installed_commit':git('rev-parse','HEAD',cwd=BASE)}))
print(json.dumps({'installed_commit':git('rev-parse','--short','HEAD',cwd=BASE),'backup':str(backup),'services_running':False},indent=2))
