"""Repair stored person times using source-frame PTS, without repeating model inference."""
import json,subprocess
from pathlib import Path
from chunk_people import chunk_data
ROOT=Path(__file__).resolve().parents[1]
for path in sorted((ROOT/'generated/people').glob('video-*.json')):
    data=json.loads(path.read_text());name=data['video_id'];source=ROOT/'generated/sources/replays-20261123'/f'{name}.mp4'
    if not source.exists():source=ROOT/'generated/sources'/f'{name}.mp4'
    frames=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','frame=best_effort_timestamp_time','-of','json',str(source)]))['frames']
    pts=[float(f['best_effort_timestamp_time'])for f in frames];stride=data['sample_stride'];indices=list(range(stride-1,len(pts),stride))
    assert len(indices)==len(data['frames']),(name,len(indices),len(data['frames']))
    for frame,index in zip(data['frames'],indices):frame['time']=round(pts[index],5)
    assert all(b['time']>a['time']for a,b in zip(data['frames'],data['frames'][1:]))
    data['timestamp_source']='ffprobe best_effort_timestamp_time';temp=path.with_suffix('.tmp');temp.write_text(json.dumps(data,separators=(',',':')));temp.replace(path);chunk_data(data)
    print('PTS',name,len(data['frames']),data['frames'][0]['time'],data['frames'][-1]['time'],flush=True)
