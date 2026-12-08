"""Download SportsMOT sequence frames and assemble them into MP4 clips."""

import argparse
import concurrent.futures as cf
import subprocess
import urllib.request
from pathlib import Path

BASE = "https://hf-mirror.com/datasets/Lekim89/sportsmot/resolve/main"
ROOT = Path(__file__).resolve().parents[1]


def fetch(seq: str, split: str, length: int, fps: int) -> Path:
    frame_dir = ROOT / "generated" / "frames_src" / seq
    frame_dir.mkdir(parents=True, exist_ok=True)

    def get(i: int) -> None:
        dst = frame_dir / f"{i:06d}.jpg"
        if dst.exists() and dst.stat().st_size > 1000:
            return
        url = f"{BASE}/{split}/{seq}/img1/{i:06d}.jpg"
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url, timeout=30) as r:
                    dst.write_bytes(r.read())
                return
            except Exception:
                if attempt == 2:
                    raise

    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        list(ex.map(get, range(1, length + 1)))

    out = ROOT / "generated" / "media" / f"{seq}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-framerate", str(fps), "-i", str(frame_dir / "%06d.jpg"),
         "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-pix_fmt", "yuv420p", str(out)],
        check=True, capture_output=True,
    )
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("seq")
    ap.add_argument("--split", default="test")
    ap.add_argument("--length", type=int, default=600)
    ap.add_argument("--fps", type=int, default=25)
    args = ap.parse_args()
    print(fetch(args.seq, args.split, args.length, args.fps))
