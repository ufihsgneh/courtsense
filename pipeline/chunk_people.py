"""Create bounded, seekable five-second person-analysis chunks."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def chunk_data(data,root=None):
    directory=(root or ROOT/'generated'/'people-chunks')/data['video_id'];directory.mkdir(parents=True,exist_ok=True)
    chunks={}
    for frame in data['frames']:chunks.setdefault(int(frame['time']//5),[]).append(frame)
    meta={k:v for k,v in data.items() if k!='frames'};meta.update(chunk_seconds=5,chunks=sorted(chunks),frames=[])
    for index,frames in chunks.items():
        path=directory/f'{index}.json';temp=path.with_suffix('.tmp');temp.write_text(json.dumps({'frames':frames},separators=(',',':')));temp.replace(path)
    (directory/'manifest.json').write_text(json.dumps(meta,separators=(',',':')))
    return meta
if __name__=='__main__':
    for path in (ROOT/'generated'/'people').glob('video-*.json'):chunk_data(json.loads(path.read_text()))
