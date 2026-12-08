"""Generate two-resolution HLS VOD bundles for fast first-frame playback."""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'generated'


def prepare(video_id,source):
    folder=OUT/'hls'/video_id
    if folder.exists():shutil.rmtree(folder)
    folder.mkdir(parents=True)
    command=[
        'ffmpeg','-hide_banner','-loglevel','error','-y','-i',str(source),
        '-map','0:v:0','-map','0:a?','-vf','scale=1600:-2','-c:v','h264_nvenc','-preset','p4','-rc','vbr','-cq','21','-b:v','2400k','-maxrate','3400k','-bufsize','5200k','-g','60','-keyint_min','60','-sc_threshold','0',
        '-c:a','aac','-b:a','96k','-ac','2',
        '-f','hls','-hls_time','2','-hls_playlist_type','vod','-hls_flags','independent_segments+program_date_time',
        '-master_pl_name','master.m3u8',
        str(folder/'stream_%v.m3u8')
    ]
    subprocess.run(command,check=True)
    return folder/'master.m3u8'


def main(only=None):
    catalog=json.loads((OUT/'catalog.json').read_text());manifest=OUT/'hls-provenance.json';provenance=json.loads(manifest.read_text()) if manifest.exists() else {'clips':{}}
    for clip in catalog:
        name=clip['video_id']
        if only and name!=only:continue
        enhanced=OUT/'enhanced'/f'{name}.mp4';source=enhanced if enhanced.exists() else OUT/'media'/f'{name}.mp4'
        playlist=prepare(name,source);provenance['clips'][name]={'playlist':str(playlist),'source':str(source),'segment_seconds':2,'version':1}
        temporary=manifest.with_suffix('.tmp');temporary.write_text(json.dumps(provenance,indent=2));temporary.replace(manifest)
        print('HLS',name,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--only');args=parser.parse_args();main(args.only)
