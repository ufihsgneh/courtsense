"""Normalize a source video and extract timestamped analysis frames."""

import argparse
import json
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def ffprobe(path: Path) -> dict:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)]
    )
    return json.loads(out)


def normalize(src: Path, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / f"{src.stem}.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(src), "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-c:a", "aac", str(dst)],
        check=True,
        capture_output=True,
    )
    return dst


def extract_frames(video: Path, frames_dir: Path, fps: int) -> None:
    frames_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(video), "-vf", f"fps={fps},scale=960:-2", str(frames_dir / "frame_%09d.jpg")],
        check=True,
        capture_output=True,
    )


def process(src: Path, fps: int) -> dict:
    meta = ffprobe(src)
    media_dir = ROOT / "generated" / "media"
    frames_dir = ROOT / "generated" / "frames" / src.stem
    video = normalize(src, media_dir)
    extract_frames(video, frames_dir, fps)
    return {"video_id": video.stem, "source": str(src), "media": str(video), "frames_dir": str(frames_dir)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--fps", type=int, default=2)
    args = ap.parse_args()
    print(json.dumps(process(Path(args.video), args.fps), ensure_ascii=False))
