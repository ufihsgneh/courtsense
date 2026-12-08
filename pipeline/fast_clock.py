"""Locate the scorebug clock once, then recognize its small crop efficiently."""
import argparse
import json
import re
from pathlib import Path

import cv2
from rapidocr_onnxruntime import RapidOCR

ROOT=Path(__file__).resolve().parents[1]


def clock_value(text):
    text=text.replace('：',':').replace('O','0')
    match=re.search(r'(?<!\d)(\d{1,2}):([0-5]\d)(?:\.(\d))?',text)
    if match:
        return int(match[1])*60+int(match[2])+(int(match[3])/10 if match[3] else 0)
    match=re.fullmatch(r'\s*(\d{1,2})\.(\d)\s*',text)
    return float(match[0]) if match and float(match[0])<60 else None


def phases_from_trace(points,duration):
    stopped=set();i=0
    while i<len(points):
        value=points[i].get('clock_seconds');j=i+1
        while value is not None and j<len(points) and points[j].get('clock_seconds')==value:j+=1
        if value is not None and j-i>=3:stopped.update(range(i+2,j))
        i=j
    phases=[]
    for i,p in enumerate(points):
        value=p.get('clock_seconds')
        previous=points[i-1].get('clock_seconds') if i else None
        state='dead_ball' if i in stopped else 'live_play' if previous is not None and value is not None and 0<previous-value<=3 else 'unknown'
        end=min(duration,p['time']+1)
        if phases and phases[-1]['phase']==state:phases[-1]['end_time']=end
        else:phases.append({'start_time':p['time'],'end_time':end,'phase':state,'source':'game_clock'})
    return phases


def read_clock(video,period=1):
    out=ROOT/'generated'/'analysis'/f'{video.stem}.clock.json';out.parent.mkdir(parents=True,exist_ok=True)
    cap=cv2.VideoCapture(str(video));duration=cap.get(cv2.CAP_PROP_FRAME_COUNT)/max(1,cap.get(cv2.CAP_PROP_FPS))
    if out.exists() and out.stat().st_mtime>=video.stat().st_mtime:return json.loads(out.read_text()),duration
    engine=RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1)
    bbox=None;bad=0;points=[];last=None
    for t in range(int(duration)):
        cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,frame=cap.read()
        point={'time':t,'clock_seconds':None,'period':period}
        if not ok:points.append(point);continue
        h,w=frame.shape[:2]
        if bbox is None or bad>=4:
            offset=int(h*.73);strip=cv2.resize(frame[offset:],None,fx=2,fy=2)
            results,_=engine(strip);choices=[]
            for box,text,score in results or []:
                v=clock_value(text);cx=sum(p[0] for p in box)/len(box)/(2*w)
                if v is not None and 0<=v<=720 and .35<cx<.8 and score>.65:
                    choices.append((abs(cx-.55),box,text,float(score),v))
            if choices:
                _,box,text,score,value=min(choices)
                x1=max(0,int(min(p[0] for p in box)/2)-4);x2=min(w,int(max(p[0] for p in box)/2)+5)
                y1=max(0,offset+int(min(p[1] for p in box)/2)-3);y2=min(h,offset+int(max(p[1] for p in box)/2)+4)
                bbox=(x1,y1,x2,y2);point.update(clock_seconds=value,text=text,ocr_score=score);bad=0
        else:
            x1,y1,x2,y2=bbox
            crop=cv2.resize(frame[y1:y2,x1:x2],None,fx=4,fy=4)
            results,_=engine(crop,use_det=False,use_cls=False,use_rec=True)
            if results:
                row=results[0] if isinstance(results[0],(list,tuple)) else results
                if len(row)>=2 and isinstance(row[0],str):
                    text,score=row[0],float(row[1]);value=clock_value(text)
                    if value is not None and 0<=value<=720 and score>.65:
                        point.update(clock_seconds=value,text=text,ocr_score=score)
            bad=0 if point['clock_seconds'] is not None else bad+1
        # Reject an isolated backwards jump from a caption mistaken for the clock.
        if last is not None and point['clock_seconds'] is not None and point['clock_seconds']>last+3:
            bad=4
        if point['clock_seconds'] is not None:last=point['clock_seconds']
        points.append(point)
        if t%60==0:print(video.stem,t,point,flush=True)
    cap.release();out.write_text(json.dumps(points,ensure_ascii=False,indent=2))
    return points,duration


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('videos',nargs='+');p.add_argument('--period',type=int,default=1);args=p.parse_args()
    for name in args.videos:
        path=Path(name);trace,duration=read_clock(path,args.period)
        phases=phases_from_trace(trace,duration);folder=ROOT/'generated'/'events';folder.mkdir(parents=True,exist_ok=True)
        (folder/f'{path.stem}.phases.json').write_text(json.dumps(phases,indent=2))
        print('DONE',path.stem,len(trace),sum(p['clock_seconds'] is not None for p in trace),flush=True)
