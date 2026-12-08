"""Replay project commands: builds never overwrite video analysis."""
import argparse,json,os,signal,subprocess,sys,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PYTHON=sys.executable
GENERATED=ROOT/'generated'
def env():
 value=dict(os.environ);value['PATH']=str(Path(PYTHON).parent)+os.pathsep+value.get('PATH','');return value
def run(cmd,cwd=ROOT,extra=None):subprocess.run([str(v) for v in cmd],cwd=cwd,env={**env(),**(extra or {})},check=True)
def stop(pidfile):
 if not pidfile.exists():return
 for name,pid in json.loads(pidfile.read_text()).items():
  try:
   cwd=Path(os.readlink(f'/proc/{pid}/cwd')).resolve()
   if cwd==ROOT or ROOT in cwd.parents:os.killpg(pid,signal.SIGTERM);print('Stopped',name,pid)
   else:print(f'Ignored stale PID entry for unrelated process {pid}')
  except (FileNotFoundError,ProcessLookupError):pass
 pidfile.unlink()
def main():
 p=argparse.ArgumentParser();p.add_argument('command',choices=['build','start','stop','test','prepare','analyze','gestures','review-gestures','import-replays','prepare-answers']);p.add_argument('--profile',choices=['lightweight','full'],default='lightweight');p.add_argument('--archive');p.add_argument('--port',type=int,default=8010);p.add_argument('--frontend-port',type=int,default=5173);p.add_argument('--worker-port',type=int,default=8011);p.add_argument('--speech-gpu',default='4');p.add_argument('--vision-gpu',default='5');p.add_argument('--detector-gpu',default='6');a=p.parse_args();GENERATED.mkdir(exist_ok=True);pidfile=GENERATED/'service-pids-v2.json'
 if a.command=='build':run(['npm','run','build'],ROOT/'frontend')
 elif a.command=='test':run([PYTHON,'-m','pytest','tests','-q'])
 elif a.command=='prepare':run([PYTHON,'pipeline/prepare_extended.py'])
 elif a.command=='import-replays':
  if not a.archive:raise SystemExit('--archive is required')
  run([PYTHON,'pipeline/import_replay_archive.py',a.archive])
 elif a.command=='analyze':
  run([PYTHON,'pipeline/analyze_replay_library.py'],extra={'COURTSENSE_PROFILE':'full','DETECTOR_GPU':a.detector_gpu,'SPEECH_GPU':a.speech_gpu})
 elif a.command=='gestures':
  run([PYTHON,'pipeline/prepare_gesture_training.py']);run([PYTHON,'pipeline/gesture_detector.py',*[GENERATED/'media'/f'{c["video_id"]}.mp4' for c in json.loads((GENERATED/'catalog.json').read_text())],'--device',a.detector_gpu])
 elif a.command=='review-gestures':run([PYTHON,'pipeline/review_gestures.py']);run([PYTHON,'-m','pipeline.scan_pose_signals']);run([PYTHON,'pipeline/verify_signal_crops.py'])
 elif a.command=='prepare-answers':run([PYTHON,'tools/build_answer_library.py'])
 elif a.command=='stop':
  run([PYTHON,'tools/service_control.py','stop']);stop(pidfile)
 elif a.command=='start':
  run([PYTHON,'tools/service_control.py','start','--profile',a.profile,'--port',a.port,'--vision-gpu',a.vision_gpu,'--speech-gpu',a.speech_gpu])
if __name__=='__main__':main()
