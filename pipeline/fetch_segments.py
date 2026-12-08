"""Download a bounded continuous excerpt, retaining segment provenance."""
import argparse
import concurrent.futures
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "shesel08/basketball-segments"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--first", type=int, default=8)
    parser.add_argument("--last", type=int, default=44)
    parser.add_argument("--name", default="selection")
    args = parser.parse_args()
    folder = ROOT / "generated" / "sources"
    folder.mkdir(parents=True, exist_ok=True)

    def download(n):
        name = f"segment_{n:03d}.mp4"
        path = folder / name
        url = f"https://hf-mirror.com/datasets/{REPO}/resolve/main/{name}"
        if not path.exists() or path.stat().st_size < 10000:
            subprocess.run(["curl", "-fsSL", "--retry", "2", "--max-time", "90", "-o", str(path), url], check=True)
        duration = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]))
        print(name, duration, flush=True)
        return {"segment": n, "path": str(path), "duration": duration, "url": url}

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        records = list(executor.map(download, range(args.first, args.last + 1)))
    records.sort(key=lambda r: r["segment"])
    manifest = folder / f"{args.name}-concat.txt"
    manifest.write_text("".join(f"file '{r['path']}'\n" for r in records))
    output = folder / f"{args.name}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(manifest), "-c", "copy", "-movflags", "+faststart", str(output)], check=True)
    (folder / f"{args.name}-provenance.json").write_text(json.dumps({"dataset": REPO, "segments": records}, indent=2))
    print("DONE", output, sum(r["duration"] for r in records), flush=True)


if __name__ == "__main__":
    main()
