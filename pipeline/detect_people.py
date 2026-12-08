"""Generate actual YOLO person detections for event evidence frames."""
import argparse
import json
from pathlib import Path

import cv2
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("videos", nargs="+")
    args = parser.parse_args()
    weights = ROOT / "models" / "yolo11n.pt"
    weights.parent.mkdir(exist_ok=True)
    model = YOLO(str(weights))
    evidence = ROOT / "generated" / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    detections = ROOT / "generated" / "detections"
    detections.mkdir(parents=True, exist_ok=True)
    for name in args.videos:
        video = Path(name)
        events = json.loads((ROOT / "generated" / "events" / f"{video.stem}.events.json").read_text())
        cap = cv2.VideoCapture(str(video))
        records = []
        for event in events:
            t = event.get("evidence_time") or event["start_time"]
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if not ok:
                continue
            result = model.predict(frame, classes=[0], conf=.25, device="cpu", verbose=False)[0]
            boxes = [{"xyxy": box.xyxy[0].tolist(), "confidence": float(box.conf[0]), "label": "person"} for box in result.boxes]
            image_path = evidence / f"{event['event_id']}.jpg"
            cv2.imwrite(str(image_path), result.plot())
            records.append({"event_id": event["event_id"], "time": t, "boxes": boxes, "model": "YOLO11n", "class": "person"})
        cap.release()
        (detections / f"{video.stem}.json").write_text(json.dumps(records, indent=2))
        print(video.stem, len(records), "evidence frames", flush=True)


if __name__ == "__main__":
    main()
