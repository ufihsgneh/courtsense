"""Read the on-screen game clock and preserve separate audio/visual evidence."""
import argparse
import json
import re
import sys
from pathlib import Path

import cv2
from rapidocr_onnxruntime import RapidOCR

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.schemas import Event


def intervals(points, duration):
    stopped = set()
    i = 0
    while i < len(points):
        j = i + 1
        value = points[i].get("clock_seconds")
        while value is not None and j < len(points) and points[j].get("clock_seconds") == value:
            j += 1
        if value is not None and j - i >= 3:
            stopped.update(range(i + 2, j))
        i = j
    result = []
    for i, point in enumerate(points):
        value = point.get("clock_seconds")
        if i in stopped:
            phase = "dead_ball"
        elif i and value is not None and points[i-1].get("clock_seconds") is not None and 0 < points[i-1]["clock_seconds"] - value <= 3:
            phase = "live_play"
        else:
            phase = "unknown"
        end = min(duration, point["time"] + 1)
        if result and result[-1]["phase"] == phase:
            result[-1]["end_time"] = end
        else:
            result.append({"start_time": point["time"], "end_time": end, "phase": phase, "source": "on-screen game clock / RapidOCR"})
    return result


def run(video, engine):
    cap = cv2.VideoCapture(str(video))
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / max(1, cap.get(cv2.CAP_PROP_FPS))
    points = []
    cached = ROOT / "generated" / "analysis" / f"{video.stem}.clock.json"
    if cached.exists() and cached.stat().st_mtime >= video.stat().st_mtime:
        points = json.loads(cached.read_text())
    else:
        for second in range(int(duration)):
            cap.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
            ok, frame = cap.read()
            point = {"time": second, "clock_seconds": None}
            if ok:
                h, w = frame.shape[:2]
                crop = cv2.resize(frame[int(h*.73):], None, fx=2, fy=2)
                texts, _ = engine(crop)
                matches = []
                for box, text, confidence in texts or []:
                    match = re.search(r"(?<!\d)(\d{1,2})[:：.](\d{2})(?!\d)", text)
                    if not match:
                        continue
                    value = int(match[1])*60 + int(match[2])
                    center = sum(p[0] for p in box)/len(box)/(2*w)
                    if 30 < value <= 720 and .35 < center < .80 and float(confidence) >= .65:
                        matches.append((abs(center-.55), value, text, float(confidence)))
                if matches:
                    _, value, text, confidence = min(matches)
                    point.update(clock_seconds=value, text=text, ocr_score=confidence)
            points.append(point)
            if second % 20 == 0:
                print(video.stem, second, point, flush=True)
        cached.parent.mkdir(parents=True, exist_ok=True)
        cached.write_text(json.dumps(points, ensure_ascii=False, indent=2))
    cap.release()
    phases = intervals(points, duration)
    out = ROOT / "generated" / "events"
    path = out / f"{video.stem}.events.json"
    existing = json.loads(path.read_text()) if path.exists() else []
    # Re-running removes only this module's derived observations before rebuilding.
    events = [e for e in existing if not e.get("source", "").startswith(("faster-whisper", "RapidOCR"))]
    cues_path = ROOT / "generated" / "sources" / f"{video.stem}.commentary-cues.json"
    cues = json.loads(cues_path.read_text()) if cues_path.exists() else []
    last_kind, last_time = None, -100
    for cue in cues:
        text = cue["text"]
        kind = "foul_mention" if re.search(r"\bfoul\b", text, re.I) else "free_throw" if re.search(r"hits the free throw|makes the free throw", text, re.I) else None
        if not kind or re.search(r"no foul|not a foul", text, re.I):
            continue
        t = min(duration-.01, cue["end"])
        if last_kind == kind and t - last_time < 15:
            continue
        if not any(e["gesture_type"] == kind and abs(e["start_time"]-t) < 8 for e in events):
            events.append(Event(event_id=f"{video.stem}_audio_{round(t*100)}",video_id=video.stem,
                start_time=t,end_time=min(duration,t+4),gesture_type=kind,status="provisional",
                evidence=["自动转写的现场解说："+text],
                missing_information=["解说转写未经人工核验；不能替代具体裁判手势识别"],
                source="faster-whisper-small/commentary",evidence_time=t).model_dump())
        last_kind,last_time=kind,t
    for p in phases:
        if p["phase"] == "dead_ball" and p["end_time"]-p["start_time"] >= 4:
            t = p["start_time"]
            if not any(abs(e["start_time"]-t) < 12 for e in events):
                events.append(Event(event_id=f"{video.stem}_clock_{round(t)}",video_id=video.stem,
                    start_time=t,end_time=p["end_time"],gesture_type="stoppage",status="provisional",
                    evidence=["画面比赛计时器连续多次保持不变。"],missing_information=["计时器停止不代表一定发生犯规"],
                    source="RapidOCR/game-clock",evidence_time=t).model_dump())
    events.sort(key=lambda e:e["start_time"])
    for target, value in [(path, events), (out / f"{video.stem}.phases.json", phases)]:
        temp = target.with_suffix(".tmp")
        temp.write_text(json.dumps(value,ensure_ascii=False,indent=2))
        temp.replace(target)
    print("DONE",video.stem,"clock reads",sum(p["clock_seconds"] is not None for p in points),"/",len(points),"events",len(events),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("videos",nargs="+")
    args = parser.parse_args()
    engine = RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1)
    for name in args.videos:
        run(Path(name),engine)
