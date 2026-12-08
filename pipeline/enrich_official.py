"""Align ESPN play records to the clip's visible game clock."""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pipeline.fast_clock import clock_value,read_clock,phases_from_trace
from backend.schemas import Event

URL='https://www.espn.com/nba/playbyplay/_/gameId/401326991'
TEAM={'9':'勇士','13':'湖人'}
NAMES={'LeBron James':'詹姆斯','Anthony Davis':'戴维斯','Andre Drummond':'德拉蒙德','Kent Bazemore':'贝兹莫尔',
 'Juan Toscano-Anderson':'托斯卡诺-安德森','Draymond Green':'格林','Stephen Curry':'库里','Andrew Wiggins':'威金斯',
 'Mychal Mulder':'穆尔德','Dennis Schroder':'施罗德','Talen Horton-Tucker':'霍顿-塔克','Kyle Kuzma':'库兹马',
 'Alex Caruso':'卡鲁索','Kevon Looney':'鲁尼','Jordan Poole':'普尔','Kentavious Caldwell-Pope':'波普',
 'Wesley Matthews':'马修斯','Montrezl Harrell':'哈雷尔'}
TYPES={
 'Shooting Foul':('shooting_foul','shooting','投篮犯规'),
 'Personal Foul':('personal_foul','contact','个人犯规'),
 'Personal Take Foul':('personal_foul','contact','主动防守犯规'),
 'Loose Ball Foul':('loose_ball_foul','loose_ball','争抢球犯规'),
 'Offensive Foul':('offensive_foul','offensive','进攻犯规'),
 'Offensive Charge':('player_control_foul','charge','进攻撞人'),
 'Blocking Foul':('blocking','blocking','阻挡犯规'),
 'Technical Foul':('technical_foul','technical','技术犯规'),
 'Double Technical Foul':('double_technical','technical','双方技术犯规'),
 'Traveling':('travel','travel','走步违例'),
 'Double Dribble':('double_dribble','double_dribble','二次运球'),
 'Out of Bounds':('out_of_bounds','out_of_bounds','出界'),
}


def participant(play,athletes):
    ids=[p.get('athlete',{}).get('id') for p in play.get('participants',[])]
    full=athletes.get(ids[0],'') if ids else ''
    return NAMES.get(full,full),full


def align_time(trace,value):
    exact=[p['time'] for p in trace if p.get('clock_seconds') is not None and abs(p['clock_seconds']-value)<.6]
    if exact:return max(0,float(exact[0])+1)
    for a,b in zip(trace,trace[1:]):
        x,y=a.get('clock_seconds'),b.get('clock_seconds')
        if x is not None and y is not None and x>value>y and x-y<=4:
            return a['time']+(x-value)/(x-y)*(b['time']-a['time'])
    return None


def enrich(video,period,plays,athletes):
    trace,duration=read_clock(video,period)
    phases=phases_from_trace(trace,duration)
    relevant=[p for p in plays if p.get('period',{}).get('number')==period]
    events=[]
    for i,play in enumerate(relevant):
        kind=play.get('type',{}).get('text','')
        if kind not in TYPES:continue
        value=clock_value(play['clock']['displayValue'])
        if value is None:continue
        start=align_time(trace,value)
        if start is None or start>=duration:continue
        group=[]
        for other in relevant[i+1:]:
            if clock_value(other['clock']['displayValue'])!=value:break
            group.append(other)
        throws=[p for p in group if p.get('type',{}).get('text','').startswith('Free Throw')]
        if kind=='Loose Ball Foul' and any(p.get('type',{}).get('text')=='Technical Foul' for p in group):
            throws=[p for p in throws if 'Technical' not in p.get('type',{}).get('text','')]
        if kind=='Technical Foul':throws=[p for p in throws if 'Technical' in p.get('type',{}).get('text','')]
        if kind=='Double Technical Foul':throws=[]
        later=[p for p in trace if p['time']>start+1 and p.get('clock_seconds') is not None and p['clock_seconds']<value-.6]
        end=min(duration,float(later[0]['time']) if later else max(start+10,duration))
        player,full=participant(play,athletes)
        tid=play.get('team',{}).get('id');opponent='13' if tid=='9' else '9' if tid=='13' else None
        shooter,shooter_full=participant(throws[0],athletes) if throws else ('','')
        ft_count=len(throws)
        explicit_counts=[int(m[1]) for p in throws if (m:=re.search(r'of (\d)',p.get('text','')))]
        if explicit_counts:ft_count=max(explicit_counts)
        elif kind=='Technical Foul' and throws:ft_count=1
        last_made=' makes ' in throws[-1].get('text','') if throws else None
        possession=None;possession_reason=None
        if throws and kind not in ('Technical Foul','Double Technical Foul'):
            if last_made:
                possession=tid;possession_reason='最后一罚命中，随后由对方从底线发球。'
            else:
                following=next((p for p in group if int(p.get('sequenceNumber',0))>int(throws[-1].get('sequenceNumber',0)) and 'Rebound' in p.get('type',{}).get('text','')),None)
                if following:possession=following.get('team',{}).get('id');possession_reason='最后一罚未中，随后篮板球归属决定控球方。'
        elif kind in ('Offensive Foul','Offensive Charge','Blocking Foul','Personal Foul','Personal Take Foul','Loose Ball Foul','Traveling','Double Dribble','Out of Bounds'):
            possession=opponent;possession_reason='按本次犯规或违例的处理，由对方发球恢复比赛。'
        foul_counts={team:sum(1 for p in relevant[:i+1] if p.get('team',{}).get('id')==team and p.get('type',{}).get('text') in TYPES and 'Foul' in p.get('type',{}).get('text','') and 'Technical' not in p.get('type',{}).get('text','')) for team in TEAM}
        gesture,rule,title=TYPES[kind]
        name=player or TEAM.get(tid,'')
        headline=(name+' · ' if name else '')+title
        involved=[cn for en,cn in NAMES.items() if en in play['text']]
        if kind=='Double Technical Foul':headline=' / '.join(involved)+' · 双方技术犯规'
        penalty=(f'{shooter or TEAM.get(opponent,"对方")}获得{ft_count}次'+('技术罚球' if kind=='Technical Foul' else '罚球')) if ft_count else '对方发球' if possession else '按原有比赛状态恢复'
        facts={'record_type':kind,'player':player,'player_english':full,'involved_players':involved,'team':TEAM.get(tid),'team_id':tid,
            'opponent':TEAM.get(opponent),'opponent_id':opponent,'shooter':shooter,'shooter_english':shooter_full,
            'free_throws':ft_count,'free_throw_results':[p['text'] for p in throws],
            'penalty':penalty,'resume_time':end,'next_possession':TEAM.get(possession),'next_possession_id':possession,
            'possession_reason':possession_reason,'last_free_throw_made':last_made,
            'score_before':{'away':play.get('awayScore'),'home':play.get('homeScore')},'quarter_foul_records':foul_counts,
            'record_id':play['id'],'record_text':play['text'],'related_records':[p['text'] for p in group if 'Foul' in p.get('type',{}).get('text','')],
            'source_label':'ESPN逐回合比赛记录','source_url':URL}
        event=Event(event_id=f'{video.stem}_{play["id"]}',video_id=video.stem,start_time=start,end_time=end,
            gesture_type=gesture,status='confirmed',evidence=[play['text']],missing_information=[],
            source='ESPN/play-by-play',facts=facts,rule_id=rule,title=headline,
            description=f'{TEAM.get(tid,"")}{name}被判{title}，{penalty}。',game_clock=play['clock']['displayValue'],period=period,record_url=URL)
        events.append(event.model_dump())
    folder=ROOT/'generated'/'events';folder.mkdir(parents=True,exist_ok=True)
    for suffix,data in [('events',events),('phases',phases)]:
        path=folder/f'{video.stem}.{suffix}.json';temp=path.with_suffix('.tmp');temp.write_text(json.dumps(data,ensure_ascii=False,indent=2));temp.replace(path)
    print('ALIGNED',video.stem,len(events),[(e['game_clock'],e['title']) for e in events],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('video');parser.add_argument('--period',type=int,required=True);args=parser.parse_args()
    summary=json.loads((ROOT/'generated'/'sources'/'espn-summary.json').read_text())
    athletes={}
    for team in summary['boxscore']['players']:
        for group in team.get('statistics',[]):
            for row in group.get('athletes',[]):
                a=row['athlete'];athletes[a['id']]=a['displayName']
    enrich(Path(args.video),args.period,summary['plays'],athletes)
