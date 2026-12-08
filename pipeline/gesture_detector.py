"""Referee-focused pose tracking and temporal gesture recognition."""
import argparse
import json
import sys
from collections import Counter,deque
from pathlib import Path

import cv2
import numpy as np
from sklearn.neighbors import KNeighborsClassifier
from ultralytics import YOLO

ROOT=Path(__file__).resolve().parents[1]
LABELS={0:('neutral','裁判'),1:('blocking','双手置髋 · 阻挡示意'),2:('holding','拉手示意'),3:('pushing','推人示意'),4:('offensive_foul','进攻犯规示意')}


def iou(a,b):
    x=max(0,min(a[2],b[2])-max(a[0],b[0]));y=max(0,min(a[3],b[3])-max(a[1],b[1]))
    return x*y/max(1,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-x*y)


def referee_score(image,box,kp):
    if min(kp[[5,6,11,12],2])<.4:return 0
    h,w=image.shape[:2];x1,y1,x2,y2=box
    if y2-y1<h*.11 or (y2-y1)/max(1,x2-x1)<1.15:return 0
    shoulder=(kp[5,:2]+kp[6,:2])/2;hip=(kp[11,:2]+kp[12,:2])/2
    if hip[1]-shoulder[1]<h*.025:return 0
    width=abs(kp[5,0]-kp[6,0])*.7
    ax=max(0,int(shoulder[0]-width/2));bx=min(w,int(shoulder[0]+width/2))
    ay=max(0,int(shoulder[1]+(hip[1]-shoulder[1])*.12));by=min(h,int(hip[1]-(hip[1]-shoulder[1])*.1))
    if bx-ax<4 or by-ay<6:return 0
    hsv=cv2.cvtColor(image[ay:by,ax:bx],cv2.COLOR_BGR2HSV)
    gray=float(np.mean((hsv[:,:,1]<65)&(hsv[:,:,2]>65)&(hsv[:,:,2]<225)))
    yellow=float(np.mean((hsv[:,:,0]>12)&(hsv[:,:,0]<40)&(hsv[:,:,1]>95)))
    if yellow>.18 or gray<.22:return 0
    return gray


def features_for(box,kp):
    x1,y1,x2,y2=box;w=max(1,(x2-x1)*1.15);h=max(1,(y2-y1)*1.1)
    points=kp[:,:2]/np.array([w,h]);nose=points[0]
    scale=np.linalg.norm(points[6]-points[5])
    if scale<.02 or min(kp[[0,5,6,7,8,9,10],2])<.4:return None
    return np.concatenate([(points[index]-nose)/scale for index in [6,8,10,5,7,9]])


def run(video,model,knn,fps,device):
    cap=cv2.VideoCapture(str(video));source_fps=cap.get(cv2.CAP_PROP_FPS) or 30;step=max(1,round(source_fps/fps))
    duration=cap.get(cv2.CAP_PROP_FRAME_COUNT)/source_fps
    frames=[];tracks={};counter=0;index=0;episodes=[];cache=ROOT/'generated'/'gestures';cache.mkdir(parents=True,exist_ok=True)
    evidence=ROOT/'generated'/'evidence';evidence.mkdir(parents=True,exist_ok=True)
    events_path=ROOT/'generated'/'events'/f'{video.stem}.events.json'
    event_data=json.loads(events_path.read_text()) if events_path.exists() else []
    read_batch=[]

    def process(batch):
        nonlocal counter
        results=model.predict([f[1] for f in batch],device=device,imgsz=960,conf=.35,verbose=False)
        for (t,image),result in zip(batch,results):
            h,w=image.shape[:2];refs=[]
            if result.keypoints is None:continue
            for box,kp in zip(result.boxes.xyxy.cpu().numpy(),result.keypoints.data.cpu().numpy()):
                score=referee_score(image,box,kp)
                if score<.22:continue
                nearby=[(iou(box,tr['box']),id) for id,tr in tracks.items() if t-tr['last']<1.2]
                match=max(nearby,default=(0,None))
                if match[0]>.25:id=match[1]
                else:counter+=1;id=counter;tracks[id]={'history':deque(maxlen=4)}
                track=tracks[id];track.update(box=box,last=t)
                feat=features_for(box,kp);raw=0;confidence=0
                if feat is not None:
                    distance,neighbors=knn.kneighbors([feat]);votes=knn.predict_proba([feat])[0]
                    prediction=int(knn.classes_[np.argmax(votes)]);confidence=float(max(votes))
                    if confidence>=.88 and float(distance[0,0])<.9:raw=prediction
                track['history'].append(raw)
                accepted=raw if raw and len(track['history'])>=3 and Counter(track['history'])[raw]>=3 else 0
                gesture,label=LABELS[accepted]
                # A raised arm can be observed without claiming to see fingers.
                raised=any(kp[wr,2]>.5 and kp[sh,2]>.5 and kp[wr,1]<kp[sh,1]-(y2-y1)*.12 for wr,sh in [(9,5),(10,6)] for y2,y1 in [(box[3],box[1])])
                if accepted==0 and raised:gesture,label='raised_arm','举手示停'
                record={'track_id':id,'bbox':(box/np.array([w,h,w,h])).round(5).tolist(),
                    'keypoints':(kp/np.array([w,h,1])).round(5).tolist(),'gesture':gesture,'label':label,'score':round(confidence,3)}
                refs.append(record)
                if gesture!='neutral':
                    previous=next((e for e in reversed(episodes) if e['track_id']==id and e['gesture']==gesture and t-e['end_time']<1.2),None)
                    if previous:previous['end_time']=t+1/fps
                    else:
                        episode={'start_time':round(t,2),'end_time':round(t+1/fps,2),'track_id':id,'gesture':gesture,'label':label}
                        episodes.append(episode)
                        a,b,c,d=[int(v) for v in box];pad=12
                        crop=image[max(0,b-pad):min(h,d+pad),max(0,a-pad):min(w,c+pad)]
                        filename=f'{video.stem}_ref_{id}_{round(t*100)}.jpg'
                        if crop.size:cv2.imwrite(str(evidence/filename),crop);episode['image']='/evidence/'+filename
            frames.append({'time':round(t,3),'referees':refs})
            for event in event_data:
                if abs(t-event['start_time'])<1/fps:
                    filename=evidence/f'{event["event_id"]}.jpg'
                    if not filename.exists():cv2.imwrite(str(filename),image)
        if frames and round(frames[-1]['time'])%60<2:print(video.stem,round(frames[-1]['time']),len(tracks),'tracks',len(episodes),'signals',flush=True)

    while True:
        ok=cap.grab()
        if not ok:break
        if index%step==0:
            ok,image=cap.retrieve()
            if ok:read_batch.append((index/source_fps,image))
            if len(read_batch)==12:process(read_batch);read_batch=[]
        index+=1
    if read_batch:process(read_batch)
    cap.release()
    episodes=[e for e in episodes if e['end_time']-e['start_time']>=.45]
    output={'fps':fps,'duration':duration,'engine':'YOLO11s-pose + normalized KNN','frames':frames,'episodes':episodes}
    (cache/f'{video.stem}.json').write_text(json.dumps(output,ensure_ascii=False,separators=(',',':')))
    print('DONE',video.stem,'referee frames',sum(bool(f['referees']) for f in frames),'signals',len(episodes),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('videos',nargs='+');p.add_argument('--fps',type=int,default=4);p.add_argument('--device',default='6');args=p.parse_args()
    data=np.load(ROOT/'models'/'gesture-training.npz');knn=KNeighborsClassifier(n_neighbors=9,weights='distance').fit(data['features'],data['labels'])
    model=YOLO(str(ROOT/'models'/'yolo11s-pose.pt'))
    for name in args.videos:run(Path(name),model,knn,args.fps,args.device)
