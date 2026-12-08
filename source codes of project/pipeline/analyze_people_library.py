"""Precompute stable per-shot person outlines for gaze selection."""
import argparse
import json
import os
import subprocess
from collections import deque
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO
import torch
cv2.setNumThreads(2)
torch.set_num_threads(2)

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'generated'


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':')))
    temporary.replace(path)


def iou(a,b):
    ix=min(a[2],b[2])-max(a[0],b[0]);iy=min(a[3],b[3])-max(a[1],b[1])
    intersection=max(0,ix)*max(0,iy)
    area_a=max(0,a[2]-a[0])*max(0,a[3]-a[1]);area_b=max(0,b[2]-b[0])*max(0,b[3]-b[1])
    return intersection/max(1e-9,area_a+area_b-intersection)


def center_distance(a,b):
    ax=(a[0]+a[2])/2;ay=(a[1]+a[3])/2;bx=(b[0]+b[2])/2;by=(b[1]+b[3])/2
    return np.hypot(ax-bx,ay-by)


def simple_tracker(detections,time,tracks,next_id,max_distance=.26):
    scores=[]
    for ti,track in enumerate(tracks):
        for di,detection in enumerate(detections):
            overlap=iou(track['bbox'],detection['bbox'])
            distance=center_distance(track['bbox'],detection['bbox'])
            score=overlap*2+max(0,1-distance/max_distance)
            if overlap>.07 or distance<max_distance:scores.append((score,ti,di))
    used_tracks=set();used_detections=set()
    for score,ti,di in sorted(scores,reverse=True):
        if ti in used_tracks or di in used_detections:continue
        track=tracks[ti];detection=detections[di]
        track.update(bbox=detection['bbox'],contour=detection['contour'],confidence=detection['confidence'],last=time,lost=0)
        track['age']+=1
        used_tracks.add(ti);used_detections.add(di)
    for ti,track in enumerate(tracks):
        if ti not in used_tracks:track['lost']+=max(.01,time-track['last'])
    result=[track for track in tracks if track['lost']<=.38]
    for di,detection in enumerate(detections):
        if di in used_detections:continue
        result.append({'id':next_id[0],'bbox':detection['bbox'],'contour':detection['contour'],
            'confidence':detection['confidence'],'first':time,'last':time,'age':1,'lost':0})
        next_id[0]+=1
    return result


def frame_signature(frame):
    small=cv2.resize(frame,(160,90));hsv=cv2.cvtColor(small,cv2.COLOR_BGR2HSV)
    histogram=cv2.calcHist([hsv],[0,1],None,[18,8],[0,180,0,256])
    cv2.normalize(histogram,histogram)
    return histogram


def contour_points(mask_points,width,height):
    polygon=np.asarray(mask_points,dtype=np.float32)
    if len(polygon)<3:return []
    polygon=cv2.approxPolyDP(polygon,max(1.2,cv2.arcLength(polygon,True)*.006),True).reshape(-1,2)
    if len(polygon)>48:
        step=max(1,len(polygon)//48);polygon=polygon[::step][:48]
    return [(round(float(x)/width,5),round(float(y)/height,5)) for x,y in polygon]


def merge_roles(video_id,time,persons,gesture_frames,gesture_episodes):
    nearest=None
    for frame in gesture_frames:
        if abs(frame['time']-time)<=.28 and frame['referees']:nearest=frame;break
    if not nearest:return persons
    for person in persons:
        for referee in nearest['referees']:
            box=referee['bbox']
            referee_center=((box[0]+box[2])/2,(box[1]+box[3])/2)
            center_inside=person['bbox'][0]<=referee_center[0]<=person['bbox'][2] and person['bbox'][1]<=referee_center[1]<=person['bbox'][3]
            if iou(person['bbox'],box)>.35 and center_inside:
                person['role']='Referee';person['role_source']='clothing_and_visual_review'
                for index,episode in enumerate(gesture_episodes):
                    if abs(episode.get('frame_time',episode['start_time'])-time)<=.8 and iou(person['bbox'],(episode.get('bbox',box) if 'bbox' in episode else box))>.16:
                        person.setdefault('event_ids',[]).append(f'{video_id}-signal-{index}')
    return persons


def analyze(video_id,original,gesture_path,model,device=6,target_fps=30):
    capture=cv2.VideoCapture(str(original))
    source_fps=capture.get(cv2.CAP_PROP_FPS) or 30
    width=int(capture.get(3));height=int(capture.get(4));duration=capture.get(cv2.CAP_PROP_FRAME_COUNT)/source_fps
    capture.release()
    stride=max(1,round(source_fps/target_fps));tracks=[];next_id=[1];shot=1;previous_signature=None;processed=0;frames=[]
    gesture=json.loads(gesture_path.read_text()) if gesture_path.exists() else {'frames':[],'episodes':[]}
    for tracker in getattr(getattr(model,'predictor',None),'trackers',[]):tracker.reset()
    timeline=[float(f['best_effort_timestamp_time']) for f in json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','json',str(original)]))['frames']]
    results=model.track(source=str(original),stream=True,tracker='botsort.yaml',persist=True,classes=[0],conf=.35,iou=.6,imgsz=832,
        half=True,device=device,max_det=30,vid_stride=stride,verbose=False)
    for result in results:
        source_index=processed*stride+(stride-1);processed+=1
        if source_index>=len(timeline):break
        time=timeline[source_index]
        signature=frame_signature(result.orig_img)
        cut=previous_signature is not None and cv2.compareHist(previous_signature,signature,cv2.HISTCMP_CORREL)<.46
        if cut:
            tracks=[];next_id=[1];shot+=1
            for tracker in getattr(model.predictor,'trackers',[]):tracker.reset()
        previous_signature=signature
        detections=[]
        boxes=result.boxes.xyxy.cpu().numpy() if result.boxes is not None else []
        masks=result.masks.xy if result.masks is not None else []
        confidences=result.boxes.conf.cpu().numpy() if result.boxes is not None else []
        for index,box in enumerate(boxes):
            x1,y1,x2,y2=box/np.array([width,height,width,height])
            person_width=max(0,x2-x1);person_height=max(0,y2-y1)
            if person_width<.015 or person_height<.07 or y2<.36 or person_width/person_height>2.1:continue
            contour=contour_points(masks[index],width,height) if index<len(masks) else []
            if not contour:continue
            detections.append({'bbox':[round(float(x1),5),round(float(y1),5),round(float(x2),5),round(float(y2),5)],
                'contour':contour,'confidence':round(float(confidences[index]),3)})
        # Associate contours with the tracker IDs on the same detection result.
        track_ids=result.boxes.id.cpu().numpy().astype(int) if result.boxes.id is not None else []
        current=[]
        for detection in detections:
            match=next((i for i,b in enumerate(boxes) if i<len(track_ids) and iou(detection['bbox'],b/np.array([width,height,width,height]))>.95),None)
            if match is None:continue
            identity=int(track_ids[match]);previous=next((t for t in tracks if t['id']==identity),None)
            current.append({**detection,'id':identity,'age':previous['age']+1 if previous else 1,'lost':0,'time':time,'velocity':[(detection['bbox'][0]+detection['bbox'][2]-previous['bbox'][0]-previous['bbox'][2])/2/max(.01,time-previous.get('time',time-.033)),(detection['bbox'][1]+detection['bbox'][3]-previous['bbox'][1]-previous['bbox'][3])/2/max(.01,time-previous.get('time',time-.033))] if previous else [0,0]})
        tracks=current
        persons=[]
        for track in tracks:
            if track['lost']>.02:continue
            quality=min(1,track['confidence']*min(1,track['age']/5)*(1-track['lost']/.38))
            person_id=f's{shot}-p{track["id"]}'
            persons.append({'person_id':person_id,'bbox':track['bbox'],'contour':track['contour'],
                'confidence':round(float(track['confidence']),3),'quality':round(quality,3),
                'track_age':track['age'],'shot':shot,'velocity':[round(v,4) for v in track['velocity']],'visibility':'visible'})
        persons=merge_roles(video_id,time,persons,gesture['frames'],gesture['episodes'])
        frames.append({'time':round(time,3),'shot':shot,'persons':persons})
        if processed%200==0:print('PEOPLE',video_id,round(time,1),len(persons),flush=True)
    # Propagate only reviewed track-level roles/relations within the same shot.
    bindings={}
    for frame in frames:
        for person in frame['persons']:
            key=person['person_id'];entry=bindings.setdefault(key,{'event_ids':set()})
            if person.get('role'):entry.update(role=person['role'],role_source=person['role_source'])
            entry['event_ids'].update(person.get('event_ids',[]))
    for frame in frames:
        for person in frame['persons']:
            binding=bindings[person['person_id']]
            if binding.get('role'):person.update(role=binding['role'],role_source=binding['role_source'])
            if binding['event_ids']:person['event_ids']=sorted(binding['event_ids'])
    output={'video_id':video_id,'duration':round(duration,3),'source_fps':round(source_fps,3),
        'sample_fps':round(source_fps/stride,3),'sample_stride':stride,'width':width,'height':height,
        'timestamp_source':'ffprobe best_effort_timestamp_time','review_version':1,'tracking_version':4,'engine':'YOLO11s-seg + BoT-SORT + sparse optical-flow camera compensation + source PTS','frames':frames}
    write_json(OUT/'people'/f'{video_id}.json',output)
    from chunk_people import chunk_data
    chunk_data(output)
    print('PEOPLE COMPLETE',video_id,len(frames),flush=True)
    return output


def main(only=None):
    (OUT/'people').mkdir(parents=True,exist_ok=True)
    model=YOLO(str(ROOT/'models/yolo11s-seg.pt'))
    device=int(os.environ.get('PEOPLE_GPU',str(0)))
    for clip in json.loads((OUT/'catalog.json').read_text()):
        name=clip['video_id']
        if only and name!=only:continue
        existing=OUT/'people'/f'{name}.json'
        if existing.exists() and json.loads(existing.read_text()).get('tracking_version')==4:continue
        original=OUT/'sources/replays-20261123'/f'{name}.mp4'
        if not original.exists():original=OUT/'sources'/f'{name}.mp4'
        analyze(name,original,OUT/'gestures'/f'{name}.json',model,device)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--only');args=parser.parse_args();main(args.only)
