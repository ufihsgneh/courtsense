"""Final single-crop identity and arm-pose check, independent of proposed labels."""
import json,re,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'generated'/'signal-verification';OUT.mkdir(parents=True,exist_ok=True)
LABELS={'raised_arm':'举臂示意','direction':'方向指示','foul_signal':'举拳信号','hands_on_hips':'双手置髋','holding':'拉手示意','pushing':'推人示意','offensive_foul':'进攻犯规示意','technical':'T形技术犯规示意','free_throw':'罚球次数示意'}
PROMPT='Inspect this SINGLE person crop. Is the person an ACTIVE basketball referee wearing a gray shirt with black sleeves and black trousers? A white polo, seated person, player, or coach must be rejected. Then describe arms/hands literally. Classify ONLY a clearly visible pose: neutral (no signal, arms down), raised_arm (arm up, fingers unclear), direction (actual extended pointing arm), foul_signal (raised closed fist), hands_on_hips (BOTH hands visibly on hips; do not assume this itself is a blocking call), holding (one hand actually grips opposite wrist), pushing (both palms forward), offensive_foul (clearly horizontal CLOSED-FIST punch, not pointing), technical (both hands form T), free_throw (clear finger-count referee signal). When torso or hands are hidden, use neutral or raised_arm, never guess a specific foul. Return ONLY JSON {"is_referee":true/false,"gesture":"one label","description":"short literal observation"}. Do not infer anything from match context.'
for name in ['broadcast-a','broadcast-b']:
 path=ROOT/'generated'/'gestures'/f'{name}.json';data=json.loads(path.read_text());accepted=[];audit=[]
 for e in data['episodes']:
  if not e.get('sampled'):accepted.append(e);continue
  image=ROOT/'generated'/e['image'].lstrip('/');cache=OUT/(Path(e['image']).stem+'.json')
  try:
   if cache.exists():result=json.loads(cache.read_text())
   else:
    req=urllib.request.Request('http://127.0.0.1:8011/describe',data=json.dumps({'images':[str(image)],'prompt':PROMPT,'max_tokens':220}).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=90) as response:text=json.load(response)['text']
    result=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',text.strip()));cache.write_text(json.dumps(result,ensure_ascii=False))
   audit.append({**e,'verification':result});g=result.get('gesture')
   good=result.get('is_referee') is True and g in LABELS
   for f in data['frames']:
    if abs(f['time']-e['start_time'])>.3:continue
    for r in f['referees']:
     if r['track_id']==e['track_id']:r.update(gesture=g if good else 'neutral',label=LABELS[g] if good else '裁判')
   if good:accepted.append({**e,'gesture':g,'label':LABELS[g],'description':result['description']})
   print(name,e['start_time'],result,flush=True)
  except Exception as error:
   print('REJECT failed verification',error,flush=True)
   for f in data['frames']:
    for r in f['referees']:
     if r['track_id']==e['track_id']:r.update(gesture='neutral',label='裁判')
 data['episodes']=accepted;path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')));(OUT/f'{name}-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2));print('DONE',name,len(accepted),flush=True)
