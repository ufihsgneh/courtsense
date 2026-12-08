"""Relink accepted referee reports to a rule only when enhanced-frame review is confident."""
import argparse
import json
import os
import subprocess
import urllib.request
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'generated'
INFERENCE=Path(os.environ.get('INFERENCE_ASSETS','/home/WangYikai/basketball-hai/generated/inference-v4'))
HTTP=urllib.request.build_opener(urllib.request.ProxyHandler({}))
RULES={'foul':'contact','blocking':'blocking','offensive_foul':'offensive','technical':'technical','travel':'travel','double_dribble':'double_dribble','out_of_bounds':'out_of_bounds'}
TITLES={'foul':'Personal foul','blocking':'Blocking foul','offensive_foul':'Offensive foul','technical':'Technical foul','travel':'Traveling','double_dribble':'Double dribble','out_of_bounds':'Out of bounds'}


def visual(images,prompt,cache):
    if cache.exists():return json.loads(cache.read_text())
    request=urllib.request.Request('http://127.0.0.1:8011/describe',data=json.dumps({
        'images':[str(path) for path in images],'prompt':prompt,'max_tokens':360
    }).encode(),headers={'Content-Type':'application/json'})
    with HTTP.open(request,timeout=180) as response:text=json.load(response)['text']
    cache.with_suffix('.txt').write_text(text)
    import re;clean=re.sub(r'^```(?:json)?\s*|\s*```$','',text.strip());value=json.loads(clean)
    cache.write_text(json.dumps(value));return value


def frame_at(capture,t):
    capture.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,frame=capture.read()
    if not ok:raise ValueError(f'Cannot decode {t}')
    return frame


def referee_box(gestures,t,track_id):
    nearest=min((frame for frame in gestures['frames'] if any(r['track_id']==track_id for r in frame['referees'])),key=lambda frame:abs(frame['time']-t),default=None)
    return next(r['bbox'] for r in nearest['referees'] if r['track_id']==track_id) if nearest and abs(nearest['time']-t)<.35 else None


def make_clip(source,destination,start,end,box,width,height):
    x1,y1,x2,y2=box;bw=x2-x1;bh=y2-y1
    cx=(x1+x2)/2;cy=(y1+y2)/2;cw=min(width,max(int(width*bw*1.7)//2*2,240));ch=min(height,max(int(height*bh*1.35)//2*2,220))
    left=max(0,min(width-cw,int((cx-cw/2)//2*2)));top=max(0,min(height-ch,int((cy-ch/2)//2*2)))
    temporary=destination.with_suffix('.partial.mp4')
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',f'{max(0,start):.3f}','-i',str(source),'-t',f'{end-start:.3f}',
        '-vf',f'crop={cw}:{ch}:{left}:{top},scale=520:-2:flags=lanczos,format=yuv420p','-an','-c:v','libx264','-crf','19','-preset','veryfast','-movflags','+faststart',str(temporary)],check=True)
    temporary.replace(destination)


def pose_supports(gestures,episode,call):
    refs=[r for f in gestures['frames'] if abs(f['time']-episode.get('frame_time',episode['start_time']))<=.15 for r in f['referees'] if r['track_id']==episode['track_id']]
    for ref in refs:
        kp=np.asarray(ref['keypoints']);box=ref['bbox'];h=max(.01,box[3]-box[1])
        if call=='out_of_bounds':
            for shoulder,elbow,wrist in [(5,7,9),(6,8,10)]:
                if min(kp[[shoulder,elbow,wrist],2])<.5:continue
                dx=abs(kp[wrist,0]-kp[shoulder,0]);dy=abs(kp[wrist,1]-kp[shoulder,1])
                upper=kp[elbow,:2]-kp[shoulder,:2];lower=kp[wrist,:2]-kp[elbow,:2]
                straight=float(np.dot(upper,lower))/max(1e-8,float(np.linalg.norm(upper)*np.linalg.norm(lower)))
                if dx>.18*h and dy<.12*h and dx>dy*1.8 and straight>.8:return True
        elif call=='foul':
            if any(min(kp[[a,b],2])>.5 and kp[b,1]<kp[a,1]-.12*h for a,b in [(5,9),(6,10)]):return True
        elif call=='blocking':
            if min(kp[[9,10,11,12],2])>.5 and max(np.linalg.norm(kp[9,:2]-kp[11,:2]),np.linalg.norm(kp[10,:2]-kp[12,:2]))<.2*h:return True
        else:return True
    return False


def process(video_id):
    catalog=next(clip for clip in json.loads((OUT/'catalog.json').read_text()) if clip['video_id']==video_id)
    source=OUT/'enhanced'/f'{video_id}.mp4';gestures=json.loads((OUT/'gestures'/f'{video_id}.json').read_text())
    events_path=OUT/'events'/f'{video_id}.events.json';events=json.loads(events_path.read_text())
    capture=cv2.VideoCapture(str(source));fps=capture.get(cv2.CAP_PROP_FPS) or 30;width=int(capture.get(3));height=int(capture.get(4));duration=capture.get(cv2.CAP_PROP_FRAME_COUNT)/fps
    output={'video_id':video_id,'review_version':1,'engine':'Qwen3-VL enhanced-frame rule linking','relations':[]}
    folder=INFERENCE/video_id;folder.mkdir(parents=True,exist_ok=True);audit=OUT/'reviews'/video_id;audit.mkdir(parents=True,exist_ok=True)
    for index,episode in enumerate(gestures['episodes']):
        time=float(episode.get('frame_time',episode['start_time']));box=referee_box(gestures,time,episode['track_id'])
        if not box:continue
        x1,y1,x2,y2=box;bw=x2-x1;bh=y2-y1;images=[]
        for offset in [-.27,0,.27]:
            sample_box=referee_box(gestures,time+offset,episode['track_id'])
            if not sample_box:continue
            x1,y1,x2,y2=sample_box;bw=x2-x1;bh=y2-y1
            frame=frame_at(capture,max(0,min(duration-.05,time+offset)));px1=max(0,int((x1-bw*.35)*width));px2=min(width,int((x2+bw*.35)*width));py1=max(0,int((y1-bh*.25)*height));py2=min(height,int((y2+bh*.25)*height))
            crop=frame[py1:py2,px1:px2].copy();cv2.rectangle(frame,(int(x1*width),int(y1*height)),(int(x2*width),int(y2*height)),(80,255,180),3)
            crop_path=folder/f'rule-{index}-{offset:+.2f}-crop.jpg';context_path=folder/f'rule-{index}-{offset:+.2f}-context.jpg';cv2.imwrite(str(crop_path),crop);cv2.imwrite(str(context_path),cv2.resize(frame,(960,round(height*960/width))));images.extend([context_path,crop_path])
        prompt=('These pairs show the SAME official before, at and after a decision. Use the enlarged crops for hand/arm shape. '
            'Classify only what is visible: foul=clear closed fist raised as a foul report; blocking=BOTH hands visibly on the hips in an active referee report, not one arm across body; '
            'offensive_foul=closed-fist punching motion; technical=both hands forming a T; travel=rotating arms; double_dribble=two hands alternating; '
            'out_of_bounds=a visibly extended pointing index finger indicating a direction, NEVER simply a raised arm. '
            'Free-throw counting, made-basket and ordinary restart raises must be unclear. Fingers that cannot be resolved are unclear. Do not guess from game outcome. '
            'Return JSON {"call":"foul|blocking|offensive_foul|technical|travel|double_dribble|out_of_bounds|unclear","confidence":0.0,"evidence":"literal arm/hand observation"}.')
        try:result=visual(images,prompt,audit/f'rule-link-v2-{index}.json')
        except Exception as error:print('RULE LINK FAILED',video_id,index,error,flush=True);continue
        call=result.get('call');confidence=float(result.get('confidence',0));event_id=f'{video_id}-signal-{index}';event=next((item for item in events if item['event_id']==event_id),None)
        if not event:continue
        if call not in RULES or confidence<.85 or not pose_supports(gestures,episode,call):
            episode['signal_type']='raised_hand' if pose_supports(gestures,episode,'foul') else 'official_report'
            episode.pop('signal_review',None)
            if event.get('source')=='enhanced_visual_review':
                event.update(rule_id='unknown',title=episode['label'],description=episode.get('description','Observed referee action.'),source='clip_observation')
                for key in ['rule_confidence','rule_evidence','rule_source']:event['facts'].pop(key,None)
            continue
        episode['signal_type']={'foul':'foul_signal'}.get(call,call)
        episode['signal_review']={'engine':'Qwen3-VL temporal crops v2','evidence':result.get('evidence'),'confidence':confidence}

        rule=RULES[call];event.update(rule_id=rule,gesture_type={'foul':'foul_signal','blocking':'blocking','offensive_foul':'offensive_foul','technical':'technical_foul','travel':'travel','double_dribble':'double_dribble','out_of_bounds':'out_of_bounds'}[call],
            title=TITLES[call]+' · referee signal',description=f'{result.get("evidence","The referee action is visible.")} Enhanced-frame review maps this to the shown rule example; the match record does not independently confirm the call.',
            evidence=(event.get('evidence') or [])+[f'Enhanced visual review ({confidence:.2f}): {result.get("evidence","")}'],source='enhanced_visual_review')
        event['facts'].update(rule_confidence=confidence,rule_evidence=result.get('evidence',''),rule_source='enhanced_visual_review',signal_clip=f'/gesture-clips/{video_id}-signal-{index:02d}.mp4')
        start=max(0,min(duration-1.2,time-.9));end=min(duration,max(start+1,time+1.35));clip_path=OUT/'gesture-clips'/f'{video_id}-signal-{index:02d}.mp4';clip_path.parent.mkdir(parents=True,exist_ok=True)
        
        if not clip_path.exists():make_clip(source,clip_path,start,end,box,width,height)
        event['facts']['signal_clip']=f'/gesture-clips/{video_id}-signal-{index:02d}.mp4'
        output['relations'].append({'event_id':event_id,'rule_id':rule,'call':call,'confidence':confidence,'evidence':result.get('evidence',''),'clip':event['facts']['signal_clip']})
        print('RULE LINK',video_id,time,call,confidence,flush=True)
    capture.release()
    gesture_path=OUT/'gestures'/f'{video_id}.json';gesture_path.write_text(json.dumps(gestures,ensure_ascii=False,indent=2))
    temporary=events_path.with_suffix('.tmp');temporary.write_text(json.dumps(events,ensure_ascii=False,indent=2));temporary.replace(events_path)
    output_path=OUT/'rule-links'/f'{video_id}.json';output_path.parent.mkdir(parents=True,exist_ok=True);temporary=output_path.with_suffix('.tmp');temporary.write_text(json.dumps(output,ensure_ascii=False,indent=2));temporary.replace(output_path)


def main(only=None):
    for clip in json.loads((OUT/'catalog.json').read_text()):
        name=clip['video_id']
        if only and name!=only:continue
        if (OUT/'enhanced'/f'{name}.mp4').exists():process(name)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--only');args=parser.parse_args();main(args.only)
