"""Extract source commentary for locating candidate officiating moments."""
import argparse
import json
from pathlib import Path

from faster_whisper import WhisperModel

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("videos", nargs="+")
args = parser.parse_args()
model = WhisperModel(str(ROOT / "models" / "faster-whisper-small"), device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True)
for name in args.videos:
    video = Path(name)
    segments, _ = model.transcribe(str(video), language="en", beam_size=3, vad_filter=True)
    results = [{"start": s.start, "end": s.end, "text": s.text} for s in segments]
    (ROOT / "generated" / "analysis" / f"{video.stem}.commentary.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print(video.name, json.dumps(results, ensure_ascii=False), flush=True)
