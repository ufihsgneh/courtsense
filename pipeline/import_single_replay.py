"""Import one numbered user replay while preserving the existing catalog."""
import hashlib
import json
import subprocess
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]


def import_replay(source: Path, number: int):
    source = source.resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    video_id = f'video-{number:02d}'
    originals = ROOT / 'generated/sources/replays-20261123'
    media = ROOT / 'generated/media'
    originals.mkdir(parents=True, exist_ok=True)
    media.mkdir(parents=True, exist_ok=True)
    original = originals / f'{video_id}{source.suffix.lower()}'
    if not original.exists() or original.stat().st_size != source.stat().st_size:
        temporary = original.with_name(original.stem + '.partial' + original.suffix)
        temporary.write_bytes(source.read_bytes())
        temporary.replace(original)
    digest = hashlib.file_digest(original.open('rb'), 'sha256').hexdigest()
    target = media / f'{video_id}.mp4'
    if not target.exists():
        temporary = target.with_name(target.stem + '.partial.mp4')
        subprocess.run([
            'ffmpeg', '-v', 'error', '-y', '-i', str(original), '-map', '0:v:0', '-map', '0:a?',
            '-vf', "scale=w='min(1600,iw)':h=-2", '-c:v', 'libx264', '-crf', '22',
            '-preset', 'veryfast', '-threads', '2', '-c:a', 'aac', '-b:a', '96k',
            '-movflags', '+faststart', str(temporary)
        ], check=True)
        temporary.replace(target)
    capture = cv2.VideoCapture(str(target))
    duration = capture.get(cv2.CAP_PROP_FRAME_COUNT) / max(1, capture.get(cv2.CAP_PROP_FPS))
    width, height = int(capture.get(3)), int(capture.get(4))
    ok, frame = capture.read()
    capture.release()
    if not ok:
        raise ValueError(f'Cannot decode {video_id}')
    cv2.imwrite(str(media / f'{video_id}.jpg'), frame)
    entry = {
        'video_id': video_id, 'title': f'Clip {number:02d}',
        'subtitle': 'Basketball replay', 'series': 'Replay library', 'period': None,
        'rule_system': 'general', 'duration': round(duration, 3),
        'poster': f'/media/{video_id}.jpg', 'available': True, 'width': width,
        'height': height, 'source': 'User-provided file',
        'source_filename': source.name, 'source_sha256': digest,
        'source_url': '', 'record_url': '', 'teams': []
    }
    catalog_path = ROOT / 'generated/catalog.json'
    catalog = json.loads(catalog_path.read_text()) if catalog_path.exists() else []
    catalog = [item for item in catalog if item.get('video_id') != video_id]
    catalog.append(entry)
    catalog.sort(key=lambda item: item['video_id'])
    temporary = catalog_path.with_suffix('.tmp')
    temporary.write_text(json.dumps(catalog, ensure_ascii=False, indent=2))
    temporary.replace(catalog_path)
    print('IMPORTED', video_id, round(duration, 2), width, height, flush=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('--number', type=int, default=11)
    args = parser.parse_args()
    import_replay(args.source, args.number)
