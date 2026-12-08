"""Import every numbered user replay, retaining originals and provenance."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import time
import zipfile
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]


def import_archive(archive: Path):
    media = ROOT / 'generated/media'
    originals = ROOT / 'generated/sources/replays-20261123'
    media.mkdir(parents=True, exist_ok=True)
    originals.mkdir(parents=True, exist_ok=True)
    catalog = []
    with zipfile.ZipFile(archive) as source:
        members = []
        for member in source.infolist():
            if member.is_dir() or not member.filename.lower().endswith('.mp4'):
                continue
            match = re.search(r'(\d+)(?:\([^)]*\))?\.mp4$', member.filename, re.I)
            if not match:
                raise ValueError(f'Cannot identify clip number: {member.filename}')
            members.append((int(match[1]), member))
        if len({number for number, _ in members}) != len(members):
            raise ValueError('Duplicate clip numbers in archive')
        for number, member in sorted(members):
            video_id = f'video-{number:02d}'
            original = originals / f'{video_id}.mp4'
            if not original.exists() or original.stat().st_size != member.file_size:
                with source.open(member) as input_, original.open('wb') as output:
                    shutil.copyfileobj(input_, output, 1024 * 1024)
            digest = hashlib.file_digest(original.open('rb'), 'sha256').hexdigest()
            target = media / f'{video_id}.mp4'
            if not target.exists():
                temporary = target.with_name(target.stem + '.partial.mp4')
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(original), '-map', '0:v:0', '-map', '0:a?',
                    '-vf', "scale=w='min(1600,iw)':h=-2", '-c:v', 'libx264', '-crf', '22', '-preset', 'veryfast',
                    '-threads', '2', '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart', str(temporary)], check=True)
                temporary.replace(target)
            capture = cv2.VideoCapture(str(target))
            duration = capture.get(cv2.CAP_PROP_FRAME_COUNT) / max(1, capture.get(cv2.CAP_PROP_FPS))
            width, height = int(capture.get(3)), int(capture.get(4))
            ok, frame = capture.read()
            capture.release()
            if not ok:
                raise ValueError(f'Cannot decode {video_id}')
            cv2.imwrite(str(media / f'{video_id}.jpg'), frame)
            catalog.append({'video_id': video_id, 'title': f'Clip {number:02d}', 'subtitle': 'Basketball replay',
                'series': 'Replay library', 'period': None, 'rule_system': 'general', 'duration': round(duration, 3),
                'poster': f'/media/{video_id}.jpg', 'available': True, 'width': width, 'height': height,
                'source': 'User-provided archive', 'source_filename': member.filename, 'source_sha256': digest,
                'source_url': '', 'record_url': '', 'teams': []})
            print('IMPORTED', video_id, round(duration, 2), width, height, flush=True)
    # The catalog changes only when all archive entries are readable.
    output = ROOT / 'generated/catalog.json'
    output.with_suffix('.tmp').write_text(json.dumps(catalog, ensure_ascii=False, indent=2))
    output.with_suffix('.tmp').replace(output)
    (ROOT / 'generated/archive-provenance.json').write_text(json.dumps({'archive': archive.name, 'clips': catalog}, ensure_ascii=False, indent=2))
    print('READY', len(catalog), 'clips', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    parser.add_argument('--wait', action='store_true')
    args = parser.parse_args()
    if args.wait:
        for _ in range(240):
            if args.archive.exists() and zipfile.is_zipfile(args.archive):
                break
            time.sleep(15)
        else:
            raise TimeoutError('Archive transfer did not finish')
    import_archive(args.archive)
