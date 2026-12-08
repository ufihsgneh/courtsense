"""Build contextual clips from a limited, continuous source range."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    if not (ROOT / "models" / "faster-whisper-small" / "model.bin").exists():
        subprocess.run([sys.executable, "pipeline/setup_models.py", "speech"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "pipeline/fetch_segments.py", "--first", "45", "--last", "80", "--name", "selection-late"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "pipeline/select_demo.py", "--source", "selection-late"], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
