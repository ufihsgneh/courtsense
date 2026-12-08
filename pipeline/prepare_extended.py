"""Publish two longer continuous excerpts and retain source boundaries."""
import json
import shutil
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    media=ROOT/'generated'/'media';media.mkdir(parents=True,exist_ok=True)
    catalog=[]
    for vid,source,period,title,segments in [
      ('broadcast-a','first-quarter',1,'第一节 · 犯规、罚球与技术犯规',[92,152]),
      ('broadcast-b','second-quarter',2,'第二节 · 进攻犯规与球权转换',[180,262])]:
        src=ROOT/'generated'/'sources'/f'{source}.mp4';dst=media/f'{vid}.mp4'
        if not dst.exists() or dst.stat().st_size!=src.stat().st_size:shutil.copyfile(src,dst)
        duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(dst)]))
        subprocess.run(['ffmpeg','-v','error','-y','-ss','3','-i',str(dst),'-frames:v','1',str(media/f'{vid}.jpg')],check=True)
        catalog.append({'video_id':vid,'title':title,'subtitle':'金州勇士 vs 洛杉矶湖人','series':'2021 NBA 附加赛',
          'period':period,'rule_system':'NBA','duration':duration,'poster':f'/media/{vid}.jpg',
          'source':'shesel08/basketball-segments','source_url':'https://huggingface.co/datasets/shesel08/basketball-segments',
          'record_url':'https://www.espn.com/nba/playbyplay/_/gameId/401326991','source_segments':segments,
          'teams':[{'id':'9','name':'金州勇士','short':'勇士','code':'GSW','color':'#f5c343','logo':'/media/gsw.png'},
                   {'id':'13','name':'洛杉矶湖人','short':'湖人','code':'LAL','color':'#b495e7','logo':'/media/lal.png'}]})
    (ROOT/'generated'/'catalog.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2))
    for filename,url in [('gsw.png','https://a.espncdn.com/i/teamlogos/nba/500/gs.png'),('lal.png','https://a.espncdn.com/i/teamlogos/nba/500/lal.png')]:
        if not (media/filename).exists():subprocess.run(['curl','-fsSL','--max-time','30','-o',str(media/filename),url],check=True)
    print('Prepared',[(c['video_id'],c['duration']) for c in catalog],flush=True)


if __name__=='__main__':main()
