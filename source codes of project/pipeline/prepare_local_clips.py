"""Register the provided local clips and leave eight stable replay slots."""
import json
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / 'generated' / 'media'
EVENTS = ROOT / 'generated' / 'events'
TEAMS = {'video-01': [{'id': 'usa', 'name': 'USA', 'short': 'USA', 'code': 'USA', 'color': '#ffffff', 'logo': ''},
                      {'id': 'srb', 'name': 'Serbia', 'short': 'SRB', 'code': 'SRB', 'color': '#c6283b', 'logo': ''}]}


def duration(path: Path) -> float:
    capture = cv2.VideoCapture(str(path))
    value = capture.get(cv2.CAP_PROP_FRAME_COUNT) / max(1, capture.get(cv2.CAP_PROP_FPS))
    capture.release()
    return round(value, 3)


def main() -> None:
    MEDIA.mkdir(parents=True, exist_ok=True)
    EVENTS.mkdir(parents=True, exist_ok=True)
    videos = sorted(MEDIA.glob('video-*.mp4'))
    catalog = []
    for index in range(1, 9):
        video_id = f'video-{index:02d}'
        path = MEDIA / f'{video_id}.mp4'
        available = path.exists()
        poster = MEDIA / f'{video_id}.jpg'
        if available:
            capture = cv2.VideoCapture(str(path))
            capture.set(cv2.CAP_PROP_POS_MSEC, 1000)
            ok, frame = capture.read()
            capture.release()
            if ok:
                cv2.imwrite(str(poster), frame)
        catalog.append({
            'video_id': video_id,
            'title': f'Clip {index}',
            'subtitle': 'Local basketball replay' if available else 'Not imported',
            'series': 'ISA401 HAI prototype',
            'period': 1,
            'rule_system': 'FIBA/NBA general',
            'duration': duration(path) if available else 0,
            'poster': f'/media/{video_id}.jpg' if poster.exists() else '',
            'source': 'User-provided replay',
            'source_url': '',
            'record_url': '',
            'source_segments': [],
            'teams': TEAMS.get(video_id, []),
            'available': available,
        })
    (ROOT / 'generated' / 'catalog.json').write_text(json.dumps(catalog, ensure_ascii=False, indent=2))

    event_path = EVENTS / 'video-01.events.json'
    if not event_path.exists() or json.loads(event_path.read_text() or '[]') == []:
        event = {
            'event_id': 'video-01-foul-review',
            'video_id': 'video-01',
            'start_time': 30.0,
            'end_time': 52.0,
            'gesture_type': 'personal_foul',
            'status': 'provisional',
            'fouling_team': None,
            'shooting_context': None,
            'evidence': ['Qwen3-VL review of sampled broadcast frames'],
            'missing_information': ['Exact responsible player', 'Exact foul type', 'Free-throw award'],
            'source': 'local_visual_review',
            'facts': {
                'player': 'Anthony Davis',
                'team': 'USA',
                'penalty': 'Play stopped; exact foul and penalty under review',
                'resume_time': 52.0,
                'record_text': 'Stoppage and official involvement are visually observed; player and foul attribution are not confirmed.',
            },
            'rule_id': 'contact',
            'game_clock': '3:29',
            'period': 1,
            'title': 'Possible USA/Serbia foul stoppage',
            'description': 'Officials stop play after contact at Q1 3:29. The available visual review does not confirm the responsible player or exact foul type.',
        }
        event_path.write_text(json.dumps([event], ensure_ascii=False, indent=2))
    print('Registered', sum(1 for item in catalog if item['available']), 'local clips out of 8')


if __name__ == '__main__':
    main()
