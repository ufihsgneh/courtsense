"""Review real pose crops, outline accepted signals, and ground clip events in commentary."""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend import speech

DEVICE=int(os.environ.get('DETECTOR_GPU','6'))
OUT=ROOT/'generated'
SHARED=Path(os.environ.get('INFERENCE_ASSETS','/home/WangYikai/basketball-hai/generated/inference-v3'))
HTTP=urllib.request.build_opener(urllib.request.ProxyHandler({}))
LABELS={'raised_hand':'Raised arm','foul_signal':'Closed-fist foul signal','direction':'Direction signal',
        'blocking':'Blocking signal','offensive_foul':'Offensive-foul signal','technical':'Technical-foul T',
        'holding':'Holding signal','pushing':'Pushing signal','travel':'Traveling signal',
        'double_dribble':'Double-dribble signal','free_throw_count':'Finger-count signal','official_report':'Referee report'}


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':')));temp.replace(path)


def visual(images,prompt,cache):
    if cache.exists():return json.loads(cache.read_text())
    req=urllib.request.Request('http://127.0.0.1:8011/describe',data=json.dumps({'images':[str(p) for p in images],'prompt':prompt,'max_tokens':768}).encode(),headers={'Content-Type':'application/json'})
    with HTTP.open(req,timeout=160) as response:text=json.load(response)['text']
    cache.with_suffix('.txt').write_text(text)
    clean=re.sub(r'^```(?:json)?\s*|\s*```$','',text.strip())
    result=json.loads(clean);write_json(cache,result);return result


def frame_at(capture,t):
    capture.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,frame=capture.read()
    if not ok:raise ValueError(f'Cannot decode frame at {t}')
    return frame


def overlap(a,b):
    intersection=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    return intersection/max(1,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection)


def activity(box,kp,height):
    if box[3]-box[1]<height*.095 or min(kp[[5,6],2])<.55:return False
    body=max(1,box[3]-box[1]);sw=max(1,abs(kp[5,0]-kp[6,0]))
    extended=any(kp[wr,2]>.5 and (kp[wr,1]<kp[sh,1]-body*.05 or abs(kp[wr,0]-kp[sh,0])>sw*.9) for wr,sh in [(9,5),(10,6)])
    touching=min(kp[[9,10],2])>.6 and np.linalg.norm(kp[9,:2]-kp[10,:2])<sw*.6
    return extended or touching


def referee_uniform(image,kp,box):
    h,w=image.shape[:2];shoulder=(kp[5,:2]+kp[6,:2])/2;sw=max(4,abs(kp[5,0]-kp[6,0]));body=box[3]-box[1]
    hip=(kp[11,:2]+kp[12,:2])/2 if min(kp[[11,12],2])>.4 else shoulder+np.array([0,body*.25])
    a=max(0,int(shoulder[0]-sw*.3));c=min(w,int(shoulder[0]+sw*.3));b=max(0,int(shoulder[1]+body*.025));d=min(h,int(hip[1]-body*.02))
    if c-a<3 or d-b<5:return False
    hsv=cv2.cvtColor(image[b:d,a:c],cv2.COLOR_BGR2HSV)
    return float(np.mean((hsv[:,:,1]<75)&(hsv[:,:,2]>60)&(hsv[:,:,2]<232)))>.25


def detect_candidates(video,model,fps=4):
    capture=cv2.VideoCapture(str(video));source_fps=capture.get(cv2.CAP_PROP_FPS) or 30;duration=capture.get(cv2.CAP_PROP_FRAME_COUNT)/source_fps
    step=max(1,round(source_fps/fps));tracks={};counter=0;frames=[];episodes=[];index=0;batch=[]
    def process(items):
        nonlocal counter
        results=model.predict([f for _,f in items],device=DEVICE,imgsz=960,conf=.35,verbose=False)
        for (t,image),result in zip(items,results):
            h,w=image.shape[:2];records=[]
            if result.keypoints is None:continue
            for box,kp in zip(result.boxes.xyxy.cpu().numpy(),result.keypoints.data.cpu().numpy()):
                if not activity(box,kp,h) or not referee_uniform(image,kp,box):continue
                matches=[(overlap(box,tr['box']),i) for i,tr in tracks.items() if t-tr['last']<.7]
                value,track=max(matches,default=(0,None))
                if value<.35:
                    counter+=1;track=counter;tracks[track]={'start':t,'rows':[]}
                tr=tracks[track];tr.update(last=t,box=box)
                record={'track_id':track,'bbox':(box/np.array([w,h,w,h])).round(5).tolist(),'keypoints':(kp/np.array([w,h,1])).round(5).tolist()}
                tr['rows'].append({'time':round(t,3),**record});records.append(record)
            frames.append({'time':round(t,3),'referees':records})
    while capture.grab():
        if index%step==0:
            ok,image=capture.retrieve()
            if ok:batch.append((index/source_fps,image))
            if len(batch)==8:process(batch);batch=[]
        index+=1
    if batch:process(batch)
    capture.release()
    # Short stable windows avoid assigning one gesture label to a long changing action.
    for track,tr in tracks.items():
        if len(tr['rows'])<3:continue
        rows=tr['rows']
        for start in range(0,len(rows),12):
            part=rows[start:start+12]
            if len(part)>=3:episodes.append({'track_id':track,'rows':part})
    return {'fps':source_fps/step,'duration':duration,'frames':frames,'candidates':episodes}


def crop_person(frame,record,pad=.12):
    h,w=frame.shape[:2];box=record['bbox'];bw=(box[2]-box[0])*w;bh=(box[3]-box[1])*h
    x1=max(0,int(box[0]*w-bw*pad));y1=max(0,int(box[1]*h-bh*pad));x2=min(w,int(box[2]*w+bw*pad));y2=min(h,int(box[3]*h+bh*pad))
    return frame[y1:y2,x1:x2].copy(),(x1,y1,x2,y2)


def reporting_pose(record):
    """Exclude walking arms at the sides before interpreting a report."""
    kp=np.array(record['keypoints']);height=record['bbox'][3]-record['bbox'][1]
    if min(kp[[5,6],2])<.6:return False
    shoulders=abs(kp[5,0]-kp[6,0])
    if min(kp[[9,10],2])>.65 and all(kp[wr,1]<kp[sh,1]-height*.12 for wr,sh in [(9,5),(10,6)]) and abs(kp[9,0]-kp[10,0])>shoulders*1.2:return False
    raised=any(kp[wr,2]>.65 and kp[wr,1]<kp[sh,1]-height*.08 for wr,sh in [(9,5),(10,6)])
    chest=min(kp[[9,10],2])>.65 and max(kp[[9,10],1])<kp[[5,6],1].mean()+height*.2
    return raised or chest


def outline(frame,record,seg_model):
    crop,rect=crop_person(frame,record);x1,y1,x2,y2=rect;h,w=frame.shape[:2];contour=[]
    if seg_model:
        result=seg_model.predict(crop,device=DEVICE,imgsz=640,conf=.4,classes=[0],verbose=False)[0]
        if result.masks is not None:
            polys=result.masks.xy
            points=np.array(record['keypoints']);torso=points[[5,6,11,12],:2].mean(axis=0)*np.array([w,h])-np.array([x1,y1])
            matches=[p for p in polys if cv2.pointPolygonTest(p.astype(np.float32),tuple(torso),False)>=0]
            polygon=min(matches,key=lambda p:cv2.contourArea(p.astype(np.float32))) if matches else None
            if polygon is not None and cv2.contourArea(polygon.astype(np.float32))>crop.shape[0]*crop.shape[1]*.08:
                polygon=cv2.approxPolyDP(polygon.astype(np.float32),1.7,True).reshape(-1,2)
                contour=((polygon+np.array([x1,y1]))/np.array([w,h])).round(5).tolist()
                cv2.polylines(crop,[polygon.astype(np.int32)],True,(15,22,25),5,cv2.LINE_AA);cv2.polylines(crop,[polygon.astype(np.int32)],True,(120,231,184),2,cv2.LINE_AA)
    kp=np.array(record['keypoints'])
    for arm in [[5,7,9],[6,8,10]]:
        if min(kp[arm,2])<.55:continue
        points=(kp[arm,:2]*np.array([w,h])-np.array([x1,y1])).astype(np.int32)
        cv2.polylines(crop,[points],False,(14,20,27),8,cv2.LINE_AA);cv2.polylines(crop,[points],False,(100,211,255),3,cv2.LINE_AA)
        cv2.circle(crop,tuple(points[-1]),7,(220,246,255),2,cv2.LINE_AA)
    return crop,contour,rect


def review_signals(video_id,original,raw,seg_model):
    folder=SHARED/video_id;folder.mkdir(parents=True,exist_ok=True);audit=OUT/'reviews'/video_id;audit.mkdir(parents=True,exist_ok=True)
    capture=cv2.VideoCapture(str(original));episodes=[];accepted_rows=defaultdict(list)
    identities={}
    grouped=defaultdict(list)
    for candidate in raw['candidates']:grouped[candidate['track_id']].extend(candidate['rows'])
    for track,rows in grouped.items():
        largest=max(rows,key=lambda r:(r['bbox'][3]-r['bbox'][1])*(r['bbox'][2]-r['bbox'][0]))
        person,_=crop_person(frame_at(capture,largest['time']),largest)
        path=folder/f'identity-{track}.jpg';cv2.imwrite(str(path),person)
        try:
            identity=visual([path],
                'Describe ONLY the central person in this crop. Do not assume this is a referee. '
                'A sleeveless numbered basketball jersey is a player. A gray-and-black short-sleeved shirt with dark trousers may be an official. '
                'Return JSON {"clothing":"literal clothing description","role":"player|referee|other|unclear"}. If indistinct use unclear.',audit/f'identity-{track}.json')
            clothing=identity.get('clothing','').lower()
            uniform=(all(term in clothing for term in ['short-sleeved','shirt','trousers']) and ('gray' in clothing or 'grey' in clothing or ('black' in clothing and 'white' in clothing)))
            # Uniform candidates still need independent context/signal review below.
            identities[track]=(identity.get('role')=='referee' or (identity.get('role')=='unclear' and uniform)) and 'sleeveless' not in clothing
        except Exception as error:
            print('IDENTITY FAILED',video_id,track,str(error),flush=True);identities[track]=False
    prompt=('The first two images crop ONE person; the next two give before/after broadcast context around that person. '
        'Classify this person and the officiating phase from visible evidence. Reject players, bench staff, resting officials and ordinary walking poses. '
        'Keep only deliberate on-court decision reporting or a clearly indicated free-throw award. Reject routine throw-in readiness, timeouts, scoring/three-point signals, live-play poses and uncertain phases. '
        'It is acceptable to recognize decision reporting without knowing the exact foul type. A raised arm does not itself establish a foul or penalty. '
        'Do not guess finger shape or contact. Hands on hips at rest are not a blocking signal; pointing is not an offensive-foul punch. '
        'Return JSON ONLY {"is_referee":true/false,"is_call_moment":true/false,"phase":"decision_report|free_throw_award|routine_restart|live_play|rest|unclear",'
        '"signal_type":"foul_signal|raised_hand|direction|blocking|offensive_foul|technical|holding|pushing|travel|double_dribble|free_throw_count|official_report",'
        '"description":"literal visible action, no guessed player blame or penalty"}. Set is_call_moment=false if phase is uncertain.')
    for i,candidate in enumerate(raw['candidates']):
        if not identities.get(candidate['track_id']):continue
        rows=candidate['rows'];mid=rows[len(rows)//2]
        if not reporting_pose(mid) or sum(reporting_pose(r) for r in rows)<2:continue
        frame=frame_at(capture,mid['time']);context=frame.copy();h,w=frame.shape[:2];b=(np.array(mid['bbox'])*np.array([w,h,w,h])).astype(int);cv2.rectangle(context,tuple(b[:2]),tuple(b[2:]),(100,250,170),3)
        person,_=crop_person(frame,mid);identity_path=folder/f'episode-identity-{i}.jpg';cv2.imwrite(str(identity_path),person)
        try:
            identity=visual([identity_path],
                'Identify ONLY the central person from clothing and location. A player wears a sleeveless numbered jersey; bench staff/coaches may wear dark polo shirts. '
                'An on-court referee wears a gray/black short-sleeved official shirt and dark trousers. Return JSON '
                '{"role":"referee|player|bench_staff|other|unclear","clothing":"literal description"}. Do not assume the person is a referee.',audit/f'episode-identity-{i}.json')
            clothes=identity.get('clothing','').lower()
            uniform='shirt' in clothes and ('gray' in clothes or 'grey' in clothes) and ('black' in clothes or 'dark' in clothes)
            if identity.get('role')!='referee' and not(identity.get('role')=='unclear' and uniform):continue
        except Exception as error:
            print('EPISODE IDENTITY FAILED',video_id,i,str(error),flush=True);continue
        images=[]
        for j,offset in enumerate([-.75,.75]):
            context_frame=frame_at(capture,max(0,min(raw['duration']-.1,mid['time']+offset)))
            cv2.rectangle(context_frame,tuple(b[:2]),tuple(b[2:]),(100,250,170),3)
            context_path=folder/f'candidate-{i}-context-{j}.jpg';cv2.imwrite(str(context_path),cv2.resize(context_frame,(960,round(h*960/w))));images.append(context_path)
        for j,row in enumerate([rows[max(0,len(rows)//2-1)],rows[min(len(rows)-1,len(rows)//2+1)]]):
            crop,_=crop_person(frame_at(capture,row['time']),row);dest=folder/f'candidate-{i}-{j}.jpg';cv2.imwrite(str(dest),crop);images.append(dest)
        try:result=visual(images[2:]+images[:2],prompt,audit/f'signal-v5-{i}.json')
        except Exception as error:print('SIGNAL REVIEW FAILED',video_id,i,str(error),flush=True);continue
        g=result.get('signal_type')
        if not(result.get('is_referee') is True and result.get('is_call_moment') is True and result.get('phase') in {'decision_report','free_throw_award'} and g in LABELS):continue
        if g=='foul_signal':
            # Check hand shape independently: an open palm/counting fingers is not a closed-fist foul signal.
            hand_images=[];kp=np.array(mid['keypoints']);radius=max(12,int((b[3]-b[1])*.10))
            for wrist in [9,10]:
                if kp[wrist,2]<.65:continue
                shoulder=5 if wrist==9 else 6
                if kp[shoulder,2]<.55 or kp[wrist,1]>=kp[shoulder,1]-(mid['bbox'][3]-mid['bbox'][1])*.05:continue
                cx,cy=(kp[wrist,:2]*np.array([w,h])).astype(int)
                hand=frame[max(0,cy-radius):min(h,cy+radius),max(0,cx-radius):min(w,cx+radius)]
                if hand.size:
                    path=folder/f'hand-{i}-{wrist}.jpg';cv2.imwrite(str(path),hand);hand_images.append(path)
            if not hand_images:
                g='official_report'
                result['description']='The official is reporting a decision. The saved frame shows the arm position; finger shape is not clear enough to identify the specific signal.'
            try:
                shape=visual(hand_images,
                    'Describe the central hand in EACH crop without guessing a basketball decision. '
                    'Is it a fully closed fist, an open palm, extended counting/pointing fingers, or too blurred/occluded to tell? '
                    'Return JSON {"hands":["closed_fist|open_palm|extended_fingers|unclear"]}. '
                    'Do not call a hand a fist if one or more fingers are visibly extended. Use unclear if indistinct.',audit/f'hand-v5-{i}.json') if hand_images else {'hands':[]}
                if 'closed_fist' not in shape.get('hands',[]):
                    g='official_report'
                    result['description']='The official is reporting a decision. The arm position is visible, but the hand does not establish a closed-fist signal.'
            except Exception as error:
                print('HAND REVIEW FAILED',video_id,i,str(error),flush=True);continue
        selected=[r for r in rows if abs(r['time']-mid['time'])<=.55]
        if any(abs(e['frame_time']-mid['time'])<1 and e['signal_type']==g for e in episodes):continue
        native,rect=crop_person(frame,mid);annotated,_,_=outline(frame,mid,seg_model)
        base=f'{video_id}-signal-{i:03d}';cv2.imwrite(str(OUT/'evidence'/f'{base}.jpg'),native,[cv2.IMWRITE_JPEG_QUALITY,96]);cv2.imwrite(str(OUT/'evidence'/f'{base}-outline.jpg'),annotated,[cv2.IMWRITE_JPEG_QUALITY,96])
        episode={'track_id':mid['track_id'],'start_time':selected[0]['time'],'end_time':selected[-1]['time']+1/raw['fps'],'frame_time':mid['time'],
            'signal_type':g,'gesture':g,'label':LABELS[g],'call_moment':True,'image':f'/evidence/{base}.jpg','outlined_image':f'/evidence/{base}-outline.jpg',
            'description':result['description'],'source_width':native.shape[1],'source_height':native.shape[0]}
        episodes.append(episode)
        for row in selected:
            src=frame_at(capture,row['time']);_,contour,_=outline(src,row,seg_model)
            accepted_rows[row['time']].append({**row,'gesture':g,'label':LABELS[g],'call_moment':True,'contour':contour})
        print('SIGNAL',video_id,round(mid['time'],2),g,flush=True)
    capture.release()
    frames=[{'time':f['time'],'referees':accepted_rows.get(f['time'],[])} for f in raw['frames']]
    result={'fps':raw['fps'],'duration':raw['duration'],'frames':frames,'episodes':sorted(episodes,key=lambda e:e['start_time']),'review_version':6,'engine':'YOLO11s-pose + Qwen3-VL identity/hand/sequence review'+(' + YOLO11n-seg outline' if seg_model else ' + pose arm outline')}
    write_json(OUT/'gestures'/f'{video_id}.json',result);return result


TERMS={'shooting':['shooting foul','two free throws','three free throws','投篮犯规','两次罚球'],
 'charge':['offensive charge','charging foul','进攻撞人'], 'offensive':['offensive foul','illegal screen','进攻犯规'],
 'blocking':['blocking foul','阻挡犯规'], 'technical':['technical foul','技术犯规'], 'double_technical':['double technical','双方技术'],
 'loose_ball':['loose ball foul','loose-ball foul','争抢球犯规'], 'travel':['traveling','travelling','走步'], 'double_dribble':['double dribble','二次运球'],
 'contact':['personal foul','foul called','a foul','犯规'], 'out_of_bounds':['out of bounds','出界']}
KINDS={'shooting':'shooting_foul','charge':'player_control_foul','offensive':'offensive_foul','blocking':'blocking','technical':'technical_foul','double_technical':'double_technical','loose_ball':'loose_ball_foul','contact':'personal_foul','travel':'travel','double_dribble':'double_dribble','out_of_bounds':'out_of_bounds'}


def overview(video_id,original,signal_data):
    audit=OUT/'reviews'/video_id;audit.mkdir(parents=True,exist_ok=True);folder=SHARED/video_id;folder.mkdir(parents=True,exist_ok=True)
    transcript_path=audit/'speech.json'
    if transcript_path.exists():transcript=json.loads(transcript_path.read_text())
    else:
        try:transcript=speech.transcribe(original,language=None)
        except Exception as error:transcript={'text':'','segments':[],'error':str(error)}
        write_json(transcript_path,transcript)
    capture=cv2.VideoCapture(str(original));duration=signal_data['duration'];images=[]
    for i,t in enumerate(np.linspace(0,max(0,duration-1),6)):
        frame=frame_at(capture,float(t));h,w=frame.shape[:2];frame=cv2.resize(frame,(960,round(h*960/w)));cv2.putText(frame,f'VIDEO TIME {t:.1f}s',(18,45),cv2.FONT_HERSHEY_SIMPLEX,.9,(70,230,255),2);dest=folder/f'overview-{i}.jpg';cv2.imwrite(str(dest),frame);images.append(dest)
    capture.release()
    prompt=('Analyze this user-provided basketball replay. Each image is labelled with VIDEO TIME. Return JSON ONLY: '
        '{"teams":["English team name","English team name"],"competition":"short English name or unknown","rule_system":"FIBA|NBA|general",'
        '"summary":"one short English sentence","calls":[{"time":0.0,"end_time":0.0,"rule_id":"shooting|charge|offensive|blocking|technical|double_technical|loose_ball|contact|travel|double_dribble|out_of_bounds|unknown",'
        '"quote":"EXACT commentary words supporting this foul type, or empty","description":"literal short English observation without guessing player responsibility"}]}. '
        'Do not infer that a player shown in closeup committed the foul. Do not invent a name, free-throw count, possession or clock. '
        'Use unknown when commentary and pictures do not establish a specific call. Times must be seconds within this video. '
        'The actual ASR commentary with segment times follows: '+'\n'.join(f'{s["start"]:.1f}-{s["end"]:.1f}: {s["text"]}' for s in transcript.get('segments',[]))[:3800])
    try:info=visual(images,prompt,audit/'overview.json')
    except Exception as error:print('OVERVIEW FAILED',video_id,error,flush=True);info={'teams':[],'calls':[],'rule_system':'general','summary':'Basketball replay'}
    events=[];speech_text=transcript.get('text','').lower()
    for i,call in enumerate(info.get('calls',[])):
        try:start=max(0,min(duration-.1,float(call['time'])));end=min(duration,max(start+2,float(call.get('end_time',start+8))))
        except (KeyError,TypeError,ValueError):continue
        key=call.get('rule_id','unknown');quote=str(call.get('quote','')).strip();normalized_quote=quote.lower()
        supported=bool(quote and normalized_quote in speech_text and any(term in normalized_quote for term in TERMS.get(key,[])))
        # An image-only opinion never becomes a confirmed foul attribution.
        if not supported:continue
        if any(abs(e['start_time']-start)<5 for e in events):continue
        events.append({'event_id':f'{video_id}-commentary-{i}','video_id':video_id,'start_time':round(start,2),'end_time':round(end,2),
          'gesture_type':KINDS.get(key,'unknown'),'status':'provisional','rule_id':key,'title':key.replace('_',' ').capitalize()+' · commentary',
          'description':call.get('description','The broadcast commentary refers to this call.'),'evidence':['Broadcast commentary: '+quote],
          'missing_information':['Independent official match record','Responsible player, if not explicitly visible'],
          'source':'broadcast_commentary','facts':{'penalty':'Exact award is not established by the available clip.','commentary':quote,'free_throws':None}})
    for i,signal in enumerate(signal_data['episodes']):
        if any(abs(e['start_time']-signal['frame_time'])<8 for e in events):continue
        if any(abs(e['start_time']-signal['frame_time'])<5 for e in events):continue
        events.append({'event_id':f'{video_id}-signal-{i}','video_id':video_id,'start_time':signal['frame_time'],'end_time':min(duration,signal['end_time']+5),
          'gesture_type':'foul_signal','status':'provisional','rule_id':'contact','title':signal['label'],'description':signal['description'],
          'evidence':['Visible referee action in sampled frames'],'missing_information':['Exact foul type and penalty'],
          'source':'visual_signal','facts':{'penalty':'The signal alone does not establish the exact penalty.','signal_label':signal['label'],'free_throws':None}})
    write_json(OUT/'events'/f'{video_id}.events.json',sorted(events,key=lambda e:e['start_time']))
    print('EVENTS',video_id,len(events),flush=True);return info


def main(only=None):
    for name in ['evidence','reviews','gestures','events']: (OUT/name).mkdir(parents=True,exist_ok=True)
    SHARED.mkdir(parents=True,exist_ok=True)
    model=YOLO(str(ROOT/'models/yolo11s-pose.pt'))
    seg_path=ROOT/'models/yolo11n-seg.pt'
    try:seg=YOLO(str(seg_path)) if seg_path.exists() else None
    except Exception:seg=None
    catalog=json.loads((OUT/'catalog.json').read_text())
    for clip in catalog:
        name=clip['video_id']
        if only and name!=only:continue
        print('ANALYZING',name,flush=True)
        original=OUT/'sources/replays-20261123'/f'{name}.mp4';raw_path=OUT/'reviews'/f'{name}-raw-poses.json'
        if raw_path.exists():raw=json.loads(raw_path.read_text())
        else:raw=detect_candidates(original,model);write_json(raw_path,raw)
        reviewed_path=OUT/'gestures'/f'{name}.json'
        if reviewed_path.exists() and json.loads(reviewed_path.read_text()).get('review_version')==6:signals=json.loads(reviewed_path.read_text())
        else:signals=review_signals(name,original,raw,seg)
        info=overview(name,original,signals)
        clip.update(subtitle=str(info.get('summary') or 'Basketball replay')[:180],rule_system=info.get('rule_system','general'))
        clip['teams']=[{'id':str(i),'name':team,'short':team,'code':team[:3].upper(),'color':'#5bafff' if i==0 else '#f67679','logo':''} for i,team in enumerate(info.get('teams',[])[:2]) if isinstance(team,str)]
        write_json(OUT/'catalog.json',catalog)
        print('COMPLETE',name,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--only');args=parser.parse_args();main(args.only)
