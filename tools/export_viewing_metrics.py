"""Export local research metrics while all web/model services remain stopped."""
import argparse,csv,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.viewing import init_viewing,read_intervals,summarize,ViewingInterval

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--kind',choices=['summary','raw'],default='summary');p.add_argument('--format',choices=['csv','json'],default='csv')
    p.add_argument('--participant');p.add_argument('--user-id');p.add_argument('--session-id');p.add_argument('--video-id');p.add_argument('--output',required=True)
    args=p.parse_args();init_viewing();rows=read_intervals(args.participant,args.user_id,args.session_id,args.video_id)
    if args.kind=='summary':rows=summarize(rows)
    out=Path(args.output);out.parent.mkdir(parents=True,exist_ok=True)
    if args.format=='json':out.write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    else:
        fields=list(rows[0]) if rows else (['user_id','participant_id','session_id','video_id','plain_video_playback_seconds','court_guide_playback_seconds','plain_video_visible_seconds','court_guide_visible_seconds'] if args.kind=='summary' else list(ViewingInterval.model_fields)+['received_at'])
        with out.open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    print(json.dumps({'output':str(out),'rows':len(rows),'kind':args.kind}))
if __name__=='__main__':main()
