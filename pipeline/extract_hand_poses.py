"""Add MediaPipe Hands landmarks and finger-labelled overlays to referee signals."""
import json
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'generated'
HAND_CONNECTIONS=[(0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),(5,9),(9,10),(10,11),(11,12),(9,13),(13,14),(14,15),(15,16),(13,17),(17,18),(18,19),(19,20),(0,17)]
FINGERS={1:((235,255,90),'thumb'),2:((80,205,255),'index'),3:((80,210,125),'middle'),4:((65,145,255),'ring'),5:((235,120,220),'pinky')}


def read_json(path,fallback):
    return json.loads(path.read_text()) if path.exists() else fallback


def write_json(path,value):
    temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2));temporary.replace(path)


def referee_at(gestures,time,track_id):
    candidates=[f for f in gestures['frames'] if abs(f['time']-time)<=.15 and any(r.get('track_id')==track_id for r in f['referees'])]
    if not candidates:return None
    frame=min(candidates,key=lambda f:abs(f['time']-time))
    return next(r for r in frame['referees'] if r.get('track_id')==track_id)


def hand_regions(referee,width,height):
    # Convert to pixels BEFORE calculating arm direction and hand extension.
    kp=np.asarray(referee['keypoints'],dtype=float);scale=np.array([width,height]);box=referee['bbox']
    body_height=(box[3]-box[1])*height
    for elbow_index,wrist_index in [(7,9),(8,10)]:
        if min(kp[elbow_index,2],kp[wrist_index,2])<.55:continue
        wrist=kp[wrist_index,:2]*scale;elbow=kp[elbow_index,:2]*scale
        shoulder=kp[5 if wrist_index==9 else 6,:2]*scale
        # Do not pick the idle hand at the official's side just because it is clearer.
        if wrist[1]>shoulder[1]+body_height*.08:continue
        arm=wrist-elbow;length=np.linalg.norm(arm)
        if length<8:continue
        # Hand centre is a fraction of the forearm length past the wrist.
        center=wrist+arm*.18;side=int(max(36,min(body_height*.3,length*.95)))
        yield wrist,center,side


def crop_variants(frame,cx,cy,side):
    height,width=frame.shape[:2]
    for scale in [1.0,1.4,1.8]:
        size=int(side*scale);left=max(0,min(width-size,cx-size//2));top=max(0,min(height-size,cy-size//2));piece=frame[top:top+size,left:left+size]
        if piece.size:yield scale,(left,top,size),cv2.resize(piece,(320,320),interpolation=cv2.INTER_CUBIC)


def detect_hand(hands,frame,cx,cy,side,wrist):
    best=None
    for scale,rect,small in crop_variants(frame,cx,cy,side):
        result=hands.process(cv2.cvtColor(small,cv2.COLOR_BGR2RGB))
        if not result.multi_hand_landmarks:continue
        for handedness,landmarks in zip(result.multi_handedness,result.multi_hand_landmarks):
            points=np.array([[point.x,point.y] for point in landmarks.landmark]);palm=np.mean(points[[0,5,9,13,17]],axis=0)
            classification=handedness.classification[0];score=float(classification.score)
            left,top,size=rect;observed_wrist=np.array([left,top])+points[0]*size
            wrist_error=float(np.linalg.norm(observed_wrist-wrist))
            span=float(np.max(np.ptp(points,axis=0)))
            # A hand belonging to a spectator/player must never pass wrist association.
            if wrist_error>max(12,side*.32) or not .12<span<.96 or score<.75:continue
            if np.any(points<-.05) or np.any(points>1.05):continue
            penalty=wrist_error/max(1,side)
            value=score-penalty*.3
            if best is None or value>best['value']:best={'value':value,'score':score,'wrist_error':wrist_error,'handedness':classification.label,'landmarks':landmarks,'points':points,'rect':rect,'scale':scale,'crop':small}
    return best


def annotate(crop,points,score,handedness):
    output=crop.copy();mask=np.zeros_like(output)
    hull=cv2.convexHull((points[[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20]]*320).astype(np.int32))
    cv2.fillConvexPoly(mask,hull,(245,255,245));output=cv2.addWeighted(output,.72,mask,.28,0)
    cv2.polylines(output,[hull],True,(255,255,255),2,cv2.LINE_AA)
    for connection in HAND_CONNECTIONS:
        finger=(connection[0]//4)+1 if connection[0]>=1 else 0;color,label=FINGERS.get(finger,((255,255,255),'palm'))
        a=tuple((points[connection[0]]*320).astype(int));b=tuple((points[connection[1]]*320).astype(int))
        cv2.line(output,a,b,color,4,cv2.LINE_AA)
    for index,point in enumerate(points):
        position=tuple((point*320).astype(int));finger=(index//4)+1 if index>=1 else 0;color,label=FINGERS.get(finger,((255,255,255),'wrist'))
        cv2.circle(output,position,3,color,-1,cv2.LINE_AA);cv2.circle(output,position,6,(25,25,25),1,cv2.LINE_AA)
        if index in [4,8,12,16,20]:cv2.putText(output,label[0].upper(),(position[0]+7,position[1]-6),cv2.FONT_HERSHEY_SIMPLEX,.48,(255,255,255),2,cv2.LINE_AA)
    cv2.putText(output,f'{handedness} hand',(8,21),cv2.FONT_HERSHEY_SIMPLEX,.58,(25,25,25),4,cv2.LINE_AA);cv2.putText(output,f'{handedness} hand',(8,21),cv2.FONT_HERSHEY_SIMPLEX,.58,(245,255,245),1,cv2.LINE_AA)
    return output


def main():
    evidence=OUT/'evidence'/'hand-poses';evidence.mkdir(parents=True,exist_ok=True)
    hands=mp.solutions.hands.Hands(static_image_mode=True,max_num_hands=2,min_detection_confidence=.65,min_tracking_confidence=.65)
    for clip in read_json(OUT/'catalog.json',[]):
        video_id=clip['video_id'];path=OUT/'gestures'/f'{video_id}.json';gestures=read_json(path,{'frames':[],'episodes':[]});source=OUT/'enhanced'/f'{video_id}.mp4'
        if not source.exists() or not gestures['episodes']:continue
        capture=cv2.VideoCapture(str(source));width=int(capture.get(3));height=int(capture.get(4))
        for index,episode in enumerate(gestures['episodes']):
            pivot=float(episode.get('frame_time',episode['start_time']));best=None
            frames=[f for f in gestures['frames'] if episode['start_time']<=f['time']<=episode['end_time'] and abs(f['time']-pivot)<=1.2]
            for f in frames:
                time=f['time'];referee=referee_at(gestures,time,episode['track_id'])
                if not referee:continue
                capture.set(cv2.CAP_PROP_POS_MSEC,time*1000);ok,frame=capture.read()
                if not ok:continue
                for wrist,center,side in hand_regions(referee,width,height):
                    result=detect_hand(hands,frame,int(center[0]),int(center[1]),side,wrist)
                    if result and (best is None or result['value']>best['value']):
                        best={**result,'time':time,'referee_track_id':referee['track_id']}
            if best:
                visual=annotate(best['crop'],best['points'],best['score'],best['handedness']);image=evidence/f'{video_id}-signal-{index:02d}.jpg';cv2.imwrite(str(image),visual,[cv2.IMWRITE_JPEG_QUALITY,96])
                episode['hand_pose']={'status':'ok','image':f'/evidence/hand-poses/{image.name}','handedness_score':round(best['score'],3),'handedness':best['handedness'],'landmark_count':21,'wrist_error_px':round(best['wrist_error'],2),'frame_time':best['time'],'referee_track_id':best['referee_track_id'],'crop':list(best['rect'])}
            else:
                # Keep official context, never publish an unverified hand crop.
                episode['hand_pose']={'status':'insufficient_detail','landmark_count':0,'frame_time':pivot,'referee_track_id':episode['track_id']}
            print('HAND_V2',video_id,index,episode['hand_pose'],flush=True)
        capture.release();gestures['hand_pose_version']=2;write_json(path,gestures)
    hands.close()


if __name__=='__main__':main()
