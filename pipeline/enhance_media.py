"""Create sharper fast-start replay masters with an open-source FFmpeg chain."""
import argparse
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'generated'


def enhance(video_id,source):
    destination=OUT/'enhanced'/f'{video_id}.mp4'
    destination.parent.mkdir(parents=True,exist_ok=True)
    temporary=destination.with_name(destination.stem+'.partial.mp4')
    filter_chain=('hqdn3d=1.1:0.9:5:5,unsharp=5:5:0.72:5:5:0.0,'
        'scale=1920:-2:flags=lanczos,format=yuv420p')
    subprocess.run([
        'ffmpeg','-hide_banner','-loglevel','error','-y',
        '-i',str(source),'-map','0:v:0','-map','0:a?','-vf',filter_chain,
        '-c:v','h264_nvenc','-preset','p4','-rc','vbr','-cq','19','-b:v','2600k',
        '-maxrate','3600k','-bufsize','5600k','-profile:v','high','-g','60',
        '-c:a','aac','-b:a','96k','-movflags','+faststart',str(temporary)
    ],check=True)
    temporary.replace(destination)
    return destination


def main(only=None):
    catalog=json.loads((OUT/'catalog.json').read_text())
    provenance_path=OUT/'enhancement.json';provenance=json.loads(provenance_path.read_text()) if provenance_path.exists() else {'clips':{}}
    for clip in catalog:
        name=clip['video_id']
        if only and name!=only:continue
        source=OUT/'media'/f'{name}.mp4';destination=enhance(name,source)
        provenance['clips'][name]={'source':str(source),'output':str(destination),'tool':'FFmpeg hqdn3d/unsharp/lanczos + h264_nvenc','version':1}
        temporary=provenance_path.with_suffix('.tmp');temporary.write_text(json.dumps(provenance,indent=2));temporary.replace(provenance_path)
        print('ENHANCED',name,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--only');args=parser.parse_args();main(args.only)
