"""Classify actual YOLO crops; visual text coordinates are never used as detections."""
import json,re,urllib.request,collections
from pathlib import Path
import cv2,numpy as np
from ultralytics import YOLO
from pipeline.review_gestures import tile
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'generated'/'pose-signals';OUT.mkdir(parents=True,exist_ok=True)
LABELS={'raised_arm':'举臂示意','direction':'方向指示','foul_signal':'举拳犯规信号','blocking':'双手置髋 · 阻挡示意','holding':'拉手示意','pushing':'推人示意','offensive_foul':'进攻犯规示意','technical':'T形技术犯规示意','free_throw':'罚球次数示意'}
PROMPT='Numbered crops from basketball broadcast. Independently inspect each crop ID. Only standing ACTIVE REFEREES in gray shirts with black sleeves, NOT players, spectators or seated officials. Classify ONLY clearly visible arm signals. neutral: arms down or no signal; raised_arm: arm raised but unclear hand; direction: straight pointing with open/index hand; foul_signal: raised CLOSED FIST; blocking: BOTH hands on HIPS with elbows out, NOT hanging arms; holding: one hand actually GRIPPING opposite wrist; pushing: BOTH palms forward push signal; offensive_foul: clearly horizontal forward CLOSED-FIST punch, not pointing; technical: BOTH hands form clear T; free_throw: visible finger-count signal in a free-throw setting. Do not guess a specific signal if hands unclear. Return ONLY JSON {"signals":[{"id":INTEGER printed below crop,"gesture":"one allowed label","description":"literal arms/hands observation"}]}. Omit neutral, unclear and non-referee IDs. Coordinates are unnecessary.'
def candidate(im,box,kp):
 h,w=im.shape[:2];a,b,c,d=box
 if d-b<100 or min(kp[[5,6],2])<.4:return False
 s=(kp[5,:2]+kp[6,:2])/2;sw=abs(kp[5,0]-kp[6,0]);hip=(kp[11,:2]+kp[12,:2])/2
 bottom=hip[1] if min(kp[[11,12],2])>.35 else s[1]+sw*1.7
 x1=max(0,int(s[0]-sw*.36));x2=min(w,int(s[0]+sw*.36));y1=max(0,int(s[1]+sw*.2));y2=min(h,int(bottom-sw*.15))
 if x2-x1<4 or y2-y1<5:return False
 hsv=cv2.cvtColor(im[y1:y2,x1:x2],cv2.COLOR_BGR2HSV);gray=np.mean((hsv[:,:,1]<70)&(hsv[:,:,2]>65)&(hsv[:,:,2]<240));yellow=np.mean((hsv[:,:,0]>12)&(hsv[:,:,0]<40)&(hsv[:,:,1]>95))
 return gray>.25 and yellow<.2
def run(name,model):
 path=ROOT/'generated'/'gestures'/f'{name}.json';data=json.loads(path.read_text());data['episodes']=[e for e in data['episodes'] if not e.get('sampled')];
 # Remove all rejected full-frame language-model boxes and their labels.
 for f in data['frames']:
  f['referees']=[r for r in f['referees'] if r['track_id']<100000]
  for r in f['referees']:
   e=next((e for e in data['episodes'] if e['track_id']==r['track_id'] and e['start_time']<=f['time']<=e['end_time']),None);r.update(gesture=e['gesture'] if e else 'neutral',label=e['label'] if e else '裁判')
 path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
 events=json.loads((ROOT/'generated'/'events'/f'{name}.events.json').read_text());times=sorted({round(max(0,e['start_time']-1)+n,2) for e in events for n in range(28) if e['start_time']+n<data['duration']})
 cap=cv2.VideoCapture(str(ROOT/'generated'/'media'/f'{name}.mp4'));records=[];tiles=[]
 for t in times:
  cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,im=cap.read()
  if not ok:continue
  h,w=im.shape[:2];result=model.predict(im,device=6,imgsz=960,conf=.4,verbose=False)[0]
  if result.keypoints is None:continue
  for box,kp in zip(result.boxes.xyxy.cpu().numpy(),result.keypoints.data.cpu().numpy()):
   if not candidate(im,box,kp):continue
   a,b,c,d=box.astype(int);pad=10;crop=im[max(0,b-pad):min(h,d+pad),max(0,a-pad):min(w,c+pad)]
   if not crop.size:continue
   i=len(records);records.append({'id':i,'time':t,'bbox':(box/np.array([w,h,w,h])).round(5).tolist(),'keypoints':(kp/np.array([w,h,1])).round(5).tolist()});tiles.append(tile(crop,str(i)));cv2.imwrite(str(OUT/f'{name}-{i}.jpg'),crop)
 print('CROPS',name,len(records),flush=True);accepted=[]
 for start in range(0,len(records),9):
  batch=records[start:start+9];imgs=tiles[start:start+9]
  while len(imgs)<9:imgs.append(np.zeros((250,220,3),np.uint8))
  sheet=OUT/f'{name}-sheet-{start}.jpg';cv2.imwrite(str(sheet),np.vstack([np.hstack(imgs[n:n+3]) for n in [0,3,6]]));cache=sheet.with_suffix('.json')
  try:
   if cache.exists():result=json.loads(cache.read_text())
   else:
    req=urllib.request.Request('http://127.0.0.1:8011/describe',data=json.dumps({'images':[str(sheet)],'prompt':PROMPT,'max_tokens':768}).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=120) as response:text=json.load(response)['text']
    cache.with_suffix('.txt').write_text(text);result=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',text.strip()));cache.write_text(json.dumps(result,ensure_ascii=False))
   if isinstance(result,list):result={'signals':result}
   for s in result.get('signals',[]):
    i=int(s['id']);g=s['gesture']
    if not start<=i<start+len(batch) or g not in LABELS:continue
    record=records[i];kp=np.array(record['keypoints']);box=record['bbox'];height=box[3]-box[1]
    if g=='blocking':
     # Both wrists must actually be close to the hips; a hanging or raised arm is not blocking.
     if min(kp[[9,10,11,12],2])<.55:continue
     if not all(abs(kp[wr,1]-kp[hip,1])<height*.12 for wr,hip in [(9,11),(10,12)]):continue
    if g=='holding' and (min(kp[[9,10],2])<.55 or np.linalg.norm(kp[9,:2]-kp[10,:2])>height*.2):continue
    accepted.append({**record,**s,'label':LABELS[g]})
  except Exception as e:print('FAILED',name,start,e,flush=True)
  print('REVIEW',name,min(start+9,len(records)),'/',len(records),'signals',len(accepted),flush=True)
 for r in accepted:
  f=min(data['frames'],key=lambda f:abs(f['time']-r['time']));ref={'track_id':200000+r['id'],'bbox':r['bbox'],'keypoints':r['keypoints'],'gesture':r['gesture'],'label':r['label']}
  # Replace overlapping generic referee with the visual classification.
  center=[(r['bbox'][0]+r['bbox'][2])/2,(r['bbox'][1]+r['bbox'][3])/2]
  f['referees']=[v for v in f['referees'] if not (v['bbox'][0]<center[0]<v['bbox'][2] and v['bbox'][1]<center[1]<v['bbox'][3])]+[ref]
  dest=ROOT/'generated'/'evidence'/f'{name}-pose-{r["id"]}.jpg';dest.write_bytes((OUT/f'{name}-{r["id"]}.jpg').read_bytes())
  data['episodes'].append({'start_time':f['time'],'end_time':f['time']+.25,'track_id':ref['track_id'],'gesture':r['gesture'],'label':r['label'],'image':'/evidence/'+dest.name,'description':r['description'],'sampled':True})
 data['episodes'].sort(key=lambda e:e['start_time']);data['engine']='YOLO11s-pose + local Qwen3-VL crop classification';data.pop('visual_review',None);path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')));(OUT/f'{name}-accepted.json').write_text(json.dumps(accepted,ensure_ascii=False,indent=2));print('DONE',name,collections.Counter(r['gesture'] for r in accepted),flush=True)
if __name__=='__main__':
 model=YOLO(str(ROOT/'models'/'yolo11s-pose.pt'))
 for name in ['broadcast-a','broadcast-b']:run(name,model)
