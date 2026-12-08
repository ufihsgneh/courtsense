"""Per-viewer playback telemetry. No sensor data or inferred human attention."""
import csv
import io
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field, model_validator

from . import store

router = APIRouter(prefix='/analytics/viewing', tags=['viewing analytics'])
ROOT = Path(__file__).resolve().parents[1]
ID = r'^[A-Za-z0-9_-]+$'


class ViewingInterval(BaseModel):
    interval_id: str = Field(min_length=8, max_length=100, pattern=ID)
    user_id: str = Field(min_length=8, max_length=100, pattern=ID)
    participant_id: str = Field(default='', max_length=64, pattern=r'^[A-Za-z0-9_-]*$')
    session_id: str = Field(min_length=8, max_length=100, pattern=ID)
    video_id: str = Field(min_length=1, max_length=150, pattern=ID)
    viewing_mode: Literal['plain_video', 'court_guide']
    explanation_mode: Literal['timing_aware', 'instant_full']
    sequence: int = Field(ge=0)
    client_start: datetime
    client_end: datetime
    elapsed_ms: float = Field(gt=0, le=20000, allow_inf_nan=False)
    visible_ms: float = Field(ge=0, le=20000, allow_inf_nan=False)
    playback_ms: float = Field(ge=0, le=20000, allow_inf_nan=False)
    media_start: float = Field(ge=0, allow_inf_nan=False)
    media_end: float = Field(ge=0, allow_inf_nan=False)
    playback_rate: float = Field(gt=0, le=16, allow_inf_nan=False)
    reason: str = Field(max_length=40, pattern=ID)
    dropped_gap_ms: float = Field(default=0, ge=0, allow_inf_nan=False)

    @model_validator(mode='after')
    def bounds(self):
        if self.client_start.tzinfo is None or self.client_end.tzinfo is None:
            raise ValueError('Client timestamps require timezone')
        if self.client_end < self.client_start:
            raise ValueError('Client timestamps are reversed')
        if not 0 <= self.playback_ms <= self.visible_ms + .01 <= self.elapsed_ms + .02:
            raise ValueError('Expected playback <= visible <= elapsed')
        return self


class ViewingBatch(BaseModel):
    intervals: list[ViewingInterval] = Field(min_length=1, max_length=40)


def init_viewing():
    with store._lock, store._conn() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.execute('''CREATE TABLE IF NOT EXISTS viewing_sessions (
            session_id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
            participant_id TEXT NOT NULL, first_received TEXT NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS viewing_intervals (
            interval_id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
            participant_id TEXT NOT NULL, session_id TEXT NOT NULL,
            video_id TEXT NOT NULL, viewing_mode TEXT NOT NULL,
            explanation_mode TEXT NOT NULL, sequence INTEGER NOT NULL,
            client_start TEXT NOT NULL, client_end TEXT NOT NULL,
            elapsed_ms REAL NOT NULL, visible_ms REAL NOT NULL,
            playback_ms REAL NOT NULL, media_start REAL NOT NULL,
            media_end REAL NOT NULL, playback_rate REAL NOT NULL,
            reason TEXT NOT NULL, dropped_gap_ms REAL NOT NULL,
            received_at TEXT NOT NULL,
            UNIQUE(session_id, sequence))''')
        c.execute('CREATE INDEX IF NOT EXISTS viewing_user_video ON viewing_intervals(user_id,session_id,video_id)')
    admin_key()


def admin_key():
    configured = os.environ.get('COURTSENSE_ANALYTICS_KEY')
    if configured:
        return configured
    path = ROOT / 'generated' / '.analytics-key'
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return path.read_text().strip()
    with os.fdopen(fd, 'w') as f:
        value = secrets.token_urlsafe(32)
        f.write(value)
    return value


def require_admin(key):
    if not key or not secrets.compare_digest(key, admin_key()):
        raise HTTPException(401, 'Researcher access key required')


def save_intervals(items):
    received = datetime.now(timezone.utc).isoformat()
    accepted = []
    with store._lock, store._conn() as c:
        for item in items:
            row = c.execute('SELECT user_id,participant_id FROM viewing_sessions WHERE session_id=?', (item.session_id,)).fetchone()
            if row and tuple(row) != (item.user_id, item.participant_id):
                raise HTTPException(409, 'Session identity cannot change')
            c.execute('INSERT OR IGNORE INTO viewing_sessions VALUES(?,?,?,?)', (item.session_id, item.user_id, item.participant_id, received))
            record = item.model_dump(mode='json')
            existing = c.execute('SELECT interval_id FROM viewing_intervals WHERE session_id=? AND sequence=?', (item.session_id,item.sequence)).fetchone()
            if existing and existing[0] != item.interval_id:
                raise HTTPException(409, 'Sequence already belongs to another interval')
            old = c.execute('SELECT session_id,sequence FROM viewing_intervals WHERE interval_id=?', (item.interval_id,)).fetchone()
            if old and tuple(old) != (item.session_id,item.sequence):
                raise HTTPException(409, 'Interval identity cannot change')
            keys = list(record) + ['received_at']
            c.execute('INSERT OR IGNORE INTO viewing_intervals (' + ','.join(keys) + ') VALUES (' + ','.join('?' for _ in keys) + ')', [*record.values(),received])
            accepted.append(item.interval_id)
    return accepted


def read_intervals(participant=None, user_id=None, session_id=None, video_id=None):
    conditions, args = [], []
    for name, value in [('participant_id',participant),('user_id',user_id),('session_id',session_id),('video_id',video_id)]:
        if value is not None:
            conditions.append(name+'=?'); args.append(value)
    with store._lock, store._conn() as c:
        c.row_factory = __import__('sqlite3').Row
        return [dict(r) for r in c.execute('SELECT * FROM viewing_intervals'+(' WHERE '+' AND '.join(conditions) if conditions else '')+' ORDER BY received_at,session_id,sequence',args)]


def summarize(rows):
    groups = {}
    for r in rows:
        key = (r['user_id'],r['participant_id'],r['session_id'],r['video_id'])
        out = groups.setdefault(key,dict(zip(['user_id','participant_id','session_id','video_id'],key)) | {
            'plain_video_playback_seconds':0.,'court_guide_playback_seconds':0.,
            'plain_video_visible_seconds':0.,'court_guide_visible_seconds':0.,
            'court_guide_on_demand_playback_seconds':0.,'court_guide_instant_playback_seconds':0.,
            'interval_count':0,'dropped_gap_seconds':0.,'first_received':r['received_at'],'last_received':r['received_at']})
        mode = r['viewing_mode']
        out[mode+'_playback_seconds'] += r['playback_ms']/1000
        out[mode+'_visible_seconds'] += r['visible_ms']/1000
        if mode == 'court_guide':
            timing = 'on_demand' if r['explanation_mode']=='timing_aware' else 'instant'
            out['court_guide_'+timing+'_playback_seconds'] += r['playback_ms']/1000
        out['interval_count'] += 1
        out['dropped_gap_seconds'] += r['dropped_gap_ms']/1000
        out['last_received'] = r['received_at']
    for out in groups.values():
        for key,value in out.items():
            if isinstance(value,float):out[key]=round(value,3)
    return list(groups.values())


@router.post('/intervals')
def ingest(batch: ViewingBatch):
    return {'acknowledged':save_intervals(batch.intervals)}


@router.get('/summary')
def summary(x_analytics_key: str | None = Header(default=None), participant: str | None = Query(default=None,max_length=64),user_id: str | None = None,session_id: str | None = None,video_id: str | None = None):
    require_admin(x_analytics_key)
    return {'unit':'seconds','grouping':['user_id','participant_id','session_id','video_id'],
            'definition':'Visible replay progress in wall-clock time, excluding pause, seeking, buffering and hidden tabs. Not evidence of attention.',
            'rows':summarize(read_intervals(participant,user_id,session_id,video_id))}


@router.get('/export')
def export_viewing(format: Literal['csv','json']='csv', kind: Literal['summary','raw']='summary', x_analytics_key: str | None = Header(default=None),participant: str | None = Query(default=None,max_length=64),user_id: str | None = None,session_id: str | None = None,video_id: str | None = None):
    require_admin(x_analytics_key)
    rows=read_intervals(participant,user_id,session_id,video_id)
    if kind=='summary':rows=summarize(rows)
    if format=='json':return rows
    headers=list(rows[0]) if rows else (['user_id','participant_id','session_id','video_id','plain_video_playback_seconds','court_guide_playback_seconds'] if kind=='summary' else list(ViewingInterval.model_fields)+['received_at'])
    stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=headers);writer.writeheader();writer.writerows(rows)
    return Response('\ufeff'+stream.getvalue(),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="courtsense-viewing-{kind}.csv"','Cache-Control':'no-store'})
