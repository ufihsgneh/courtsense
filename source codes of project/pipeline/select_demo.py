"""Select two nonoverlapping contextual clips around commentary foul cues."""
import json
import argparse
import re
import subprocess
from pathlib import Path

from faster_whisper import WhisperModel

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="selection")
    parser.add_argument("--scan-only", action="store_true")
    args = parser.parse_args()
    source = ROOT / "generated" / "sources" / f"{args.source}.mp4"
    cache = source.with_suffix(".commentary.json")
    if cache.exists() and cache.stat().st_mtime >= source.stat().st_mtime:
        commentary = json.loads(cache.read_text())
    else:
        model = WhisperModel(str(ROOT / "models" / "faster-whisper-small"), device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True)
        segments, _ = model.transcribe(str(source), language="en", beam_size=3, vad_filter=True)
        commentary = []
        for segment in segments:
            item = {"start": segment.start, "end": segment.end, "text": segment.text.strip()}
            commentary.append(item)
            print(json.dumps(item), flush=True)
        cache.write_text(json.dumps(commentary, indent=2))
    duration = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(source)]))
    cues = [s for s in commentary if re.search(r"\bfoul\b|free.throw|at the line|shoot two", s["text"], re.I)]
    (ROOT / "generated" / "sources" / "foul-candidates.json").write_text(json.dumps(cues, indent=2))
    print("CANDIDATES", json.dumps(cues), flush=True)
    if args.scan_only:
        return
    if not cues:
        raise SystemExit("No commentary foul cues found; choose a different source range.")
    # Preserve the lead-in and the restart. Selection does not label a foul as fact.
    first = cues[0]
    start_a = max(0, first["start"] - 30)
    end_a = min(duration, start_a + 120)
    next_cue = next((s for s in cues if s["start"] - 25 >= end_a), None)
    if next_cue:
        start_b = max(end_a, next_cue["start"] - 30)
    else:
        start_b = max(end_a, duration - 120)
    end_b = min(duration, start_b + 120)
    if end_b - start_b < 45:
        raise SystemExit("Not enough independent footage for the second clip.")
    catalog, provenance = [], []
    for vid, a, b, label in [("demo-a", start_a, end_a, "片段一"), ("demo-b", start_b, end_b, "片段二")]:
        media = ROOT / "generated" / "media" / f"{vid}.mp4"
        temp = media.with_name(vid + ".building.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-i", str(source), "-t", str(b-a),
            "-vf", "scale=960:-2", "-r", "25", "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", str(temp)], check=True)
        temp.replace(media)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "3", "-i", str(media), "-frames:v", "1", str(media.with_suffix(".jpg"))], check=True)
        clip_cues = [{**s, "start": s["start"]-a, "end": s["end"]-a} for s in cues if a <= s["start"] < b]
        (ROOT / "generated" / "sources" / f"{vid}.commentary-cues.json").write_text(json.dumps(clip_cues, indent=2))
        title = "片段一 · 犯规与罚球" if vid == "demo-a" else "片段二 · 判罚与恢复"
        catalog.append({"video_id": vid, "title": title, "subtitle": "金州勇士 vs 洛杉矶湖人 · 2021 附加赛",
            "rule_system": "NBA", "source": "shesel08/basketball-segments", "source_url": "https://huggingface.co/datasets/shesel08/basketball-segments",
            "poster": f"/media/{vid}.jpg", "duration": b-a, "analysis_note": "本地模型观察待核验；素材由连续源分段截取"})
        provenance.append({"video_id": vid, "selection_start": a, "selection_end": b, "commentary_cues": clip_cues})
    (ROOT / "generated" / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2))
    (ROOT / "generated" / "provenance.json").write_text(json.dumps({"dataset": "shesel08/basketball-segments",
        "source_segments": json.loads((source.parent / f"{args.source}-provenance.json").read_text()), "clips": provenance}, ensure_ascii=False, indent=2))
    print("DONE", provenance, flush=True)


if __name__ == "__main__":
    main()
