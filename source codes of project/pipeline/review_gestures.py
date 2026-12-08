"""Offline visual review of pose candidates. Never use match records as gesture labels."""
import json,re,urllib.request,collections,shutil
from pathlib import Path
import cv2,numpy as np
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'generated'/'gesture-review';OUT.mkdir(parents=True,exist_ok=True)
LABELS={'neutral':'裁判','raised_arm':'举臂示意','blocking':'双手置髋 · 阻挡示意','holding':'拉手示意','pushing':'推人示意','offensive_foul':'进攻犯规示意','technical':'技术犯规示意','free_throw':'罚球次数示意'}
def ask(path,prompt):
 req=urllib.request.Request('http://127.0.0.1:8011/describe',data=json.dumps({'images':[str(path)],'prompt':prompt,'max_tokens':600}).encode(),headers={'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=120) as response:text=json.load(response)['text']
 match=re.search(r'\{.*\}',text,re.S)
 if not match:raise ValueError(text)
 return json.loads(match.group())
def crop(cap,t,box):
 cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,im=cap.read()
 if not ok:return np.zeros((200,150,3),np.uint8)
 h,w=im.shape[:2];a,b,c,d=box;pad=.025
 return im[max(0,int((b-pad)*h)):min(h,int((d+pad)*h)),max(0,int((a-pad)*w)):min(w,int((c+pad)*w))]
def tile(image,label):
 c=np.zeros((250,220,3),np.uint8);h,w=image.shape[:2];s=min(220/max(1,w),220/max(1,h));im=cv2.resize(image,(max(1,int(w*s)),max(1,int(h*s))));c[:im.shape[0],:im.shape[1]]=im;cv2.putText(c,label,(6,242),0,.5,(255,255,255),1);return c
def main(name):
 path=ROOT/'generated'/'gestures'/f'{name}.json';raw=path.with_suffix('.raw.json')
 if not raw.exists():shutil.copy2(path,raw)
 data=json.loads(raw.read_text());tracks=collections.defaultdict(list)
 for f in data['frames']:
  for r in f['referees']:tracks[r['track_id']].append((f['time'],r))
 cap=cv2.VideoCapture(str(ROOT/'generated'/'media'/f'{name}.mp4'));ids=[i for i,v in tracks.items() if len(v)>=8];accepted=set();audit=[]
 for start in range(0,len(ids),9):
  batch=ids[start:start+9];tiles=[]
  for i in batch:
   t,r=max(tracks[i],key=lambda item:(item[1]['bbox'][3]-item[1]['bbox'][1]));tiles.append(tile(crop(cap,t,r['bbox']),str(i)))
  while len(tiles)<9:tiles.append(np.zeros((250,220,3),np.uint8))
  sheet=OUT/f'{name}-tracks-{start}.jpg';cv2.imwrite(str(sheet),np.vstack([np.hstack(tiles[n:n+3]) for n in [0,3,6]]))
  cache=sheet.with_suffix('.json')
  try:
   result=json.loads(cache.read_text()) if cache.exists() else ask(sheet,'This numbered contact sheet contains basketball broadcast person crops. Which IDs are ACTIVE basketball referees wearing gray shirts with black sleeves and black trousers, standing on court? Exclude spectators, seated staff, coaches, players, and uncertain crops. Return ONLY JSON: {"referee_ids":[integer IDs]}. The IDs are printed below each crop.')
   cache.write_text(json.dumps(result));accepted.update(int(i) for i in result.get('referee_ids',[]) if int(i) in batch)
  except Exception as e:print('REVIEW FAILED',sheet,e,flush=True)
  print(name,'tracks',start+len(batch),'/',len(ids),'accepted',len(accepted),flush=True)
 # Review short temporal sequences; KNN outputs are only candidate proposals.
 candidates=[]
 for episode in data['episodes']:
  if episode['track_id'] in accepted:candidates.append(episode)
 # Include horizontal arm poses that the cross-domain classifier might miss.
 for i in accepted:
  values=tracks[i]
  for n in range(0,len(values),12):
   t,r=values[n];kp=np.array(r['keypoints']);sw=abs(kp[5,0]-kp[6,0]);horizontal=any(kp[wr,2]>.65 and abs(kp[wr,0]-kp[sh,0])>sw*1.5 and abs(kp[wr,1]-kp[sh,1])<.06 for wr,sh in [(9,5),(10,6)])
   if horizontal and not any(e['track_id']==i and abs(e['start_time']-t)<3 for e in candidates):candidates.append({'track_id':i,'start_time':t,'end_time':min(t+2,values[-1][0])})
 confirmed=[]
 for index,e in enumerate(candidates):
  values=[v for v in tracks[e['track_id']] if e['start_time']-.1<=v[0]<=e['end_time']+.1]
  if not values:continue
  chosen=[values[0],values[len(values)//2],values[-1]];sheet=OUT/f'{name}-signal-{index}.jpg';cv2.imwrite(str(sheet),np.hstack([tile(crop(cap,t,r['bbox']),str(round(t,1))) for t,r in chosen]));cache=sheet.with_suffix('.json')
  try:
   result=json.loads(cache.read_text()) if cache.exists() else ask(sheet,'Three consecutive crops of the SAME basketball referee. Describe the visible arms literally, then classify ONLY an unambiguous signal. blocking requires BOTH hands on HIPS (arms hanging down is neutral); holding requires one hand GRIPPING opposite wrist/forearm; offensive_foul requires clear directional extended-arm punch signal, not just ordinary pointing; technical requires clear T shape; free_throw requires clearly visible finger count; raised_arm only means arm raised, not automatically foul or stop. Do not infer a foul from match context. Return ONLY JSON {"gesture":"neutral|raised_arm|blocking|holding|pushing|offensive_foul|technical|free_throw|uncertain", "description":"short literal arm description", "confident":true/false}. If unclear, choose uncertain.')
   cache.write_text(json.dumps(result,ensure_ascii=False));audit.append({**e,**result})
   g=result.get('gesture','uncertain')
   if result.get('confident') is True and g in LABELS and g!='neutral':confirmed.append({**e,'gesture':g,'label':LABELS[g],'image':'/evidence/'+Path(e.get('image','')).name if e.get('image') else ''})
  except Exception as error:print('SIGNAL REVIEW FAILED',error,flush=True)
  print(name,'signal',index+1,'/',len(candidates),result if 'result' in locals() else {},flush=True)
 for f in data['frames']:
  f['referees']=[r for r in f['referees'] if r['track_id'] in accepted]
  for r in f['referees']:
   signal=next((e for e in confirmed if e['track_id']==r['track_id'] and e['start_time']<=f['time']<=e['end_time']),None)
   r['gesture']=signal['gesture'] if signal else 'neutral';r['label']=signal['label'] if signal else '裁判';r.pop('score',None)
 data['episodes']=confirmed;data['engine']='YOLO11s-pose + KNN proposals + Qwen3-VL visual review';data['reviewed']=True
 path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')));(OUT/f'{name}-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2));cap.release();print('REVIEW DONE',name,len(accepted),'tracks',len(confirmed),'signals',flush=True)
if __name__=='__main__':
 for name in ['broadcast-a','broadcast-b']:main(name)
