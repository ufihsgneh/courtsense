"""Keep only visual referee crops that Qwen confirms are officiating call moments."""
import argparse
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_URL = 'http://127.0.0.1:8011'
LABELS = {
    'raised_hand': 'Raised hand',
    'foul_signal': 'Foul signal',
    'direction_signal': 'Direction signal',
    'technical_t': 'Technical T',
    'free_throw_count': 'Free-throw count',
    'stop_signal': 'Stop signal',
}
PROMPT = '''Inspect one basketball broadcast crop. First decide whether this is an ACTIVE on-court referee wearing a gray shirt with black sleeves. Then decide whether this same person is visibly making an officiating call signal (not merely standing, walking, appealing, clapping, or talking). A signal must be visually clear: raised hand, closed-fist foul signal, horizontal direction signal, T-shape, stop signal, or free-throw finger count. Do not infer a call from players falling or from match context. Return ONLY JSON with fields:
{"is_referee": true/false, "is_call_moment": true/false, "signal_type": "none|raised_hand|foul_signal|direction_signal|technical_t|free_throw_count|stop_signal", "description": "short literal description", "confidence": 0.0-1.0}
When hands are hidden, ambiguous, or the person is uncertain, use is_call_moment=false.'''


def ask(image: Path) -> dict:
    request = urllib.request.Request(MODEL_URL + '/describe', data=json.dumps({
        'images': [str(image)], 'prompt': PROMPT, 'max_tokens': 260,
    }).encode(), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(request, timeout=90) as response:
        text = json.load(response)['text']
    clean = re.sub(r'^```(?:json)?\s*|\s*```$', '', text.strip())
    match = re.search(r'\{.*\}', clean, re.S)
    if not match:
        raise ValueError(text)
    return json.loads(match.group())


def run(video_id: str) -> None:
    review_dir = ROOT / 'generated' / 'gesture-review'
    review_dir.mkdir(parents=True, exist_ok=True)
    path = ROOT / 'generated' / 'gestures' / f'{video_id}.json'
    data = json.loads(path.read_text())
    retained = []
    audit = []
    for episode in data['episodes']:
        image = ROOT / 'generated' / episode['image'].lstrip('/')
        try:
            result = ask(image)
        except Exception as error:
            print('REVIEW FAILED', episode.get('image'), error, flush=True)
            continue
        label = LABELS.get(result.get('signal_type'), 'Referee signal')
        keep = result.get('is_referee') is True and result.get('is_call_moment') is True and result.get('confidence', 0) >= .72
        audit.append({**episode, 'review': result, 'retained': keep})
        print(episode['image'], result, 'KEEP' if keep else 'DROP', flush=True)
        if keep:
            retained.append({**episode, 'call_moment': True, 'signal_type': result['signal_type'], 'label': label})

    kept_keys = {(item['track_id'], round(item['start_time'], 2)) for item in retained}
    for frame in data['frames']:
        keep_refs = []
        for ref in frame['referees']:
            match = next((item for item in retained if item['track_id'] == ref['track_id'] and item['start_time'] - .2 <= frame['time'] <= item['end_time'] + .2), None)
            if match:
                ref.update(gesture=match['signal_type'], label=match['label'], call_moment=True)
                keep_refs.append(ref)
        frame['referees'] = keep_refs
    data['episodes'] = retained
    data['call_moment_review'] = 'Qwen3-VL crop review; non-call candidates removed'
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')))
    (review_dir / f'{video_id}-call-moments.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))
    print('DONE', video_id, len(retained), 'retained signals', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('video_id')
    args = parser.parse_args()
    run(args.video_id)
