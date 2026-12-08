"""Download the local visual/text model and higher quality speech model."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
from huggingface_hub import snapshot_download

ROOT = Path(__file__).resolve().parents[1]


def download(kind):
    if kind == "vision":
        path = snapshot_download("Qwen/Qwen3-VL-8B-Instruct", max_workers=2)
    else:
        path = snapshot_download("Systran/faster-whisper-large-v3", local_dir=ROOT / "models" / "faster-whisper-large-v3",
            allow_patterns=["model.bin", "config.json", "tokenizer.json", "vocabulary.*", "preprocessor_config.json"], max_workers=2)
    (ROOT / "generated" / f"{kind}-model-path.txt").write_text(path)
    print(kind, path, flush=True)
    return kind,path


if __name__ == "__main__":
    (ROOT / "generated").mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as executor:
        result = dict(executor.map(download,["vision","speech"]))
    (ROOT / "generated" / "upgrade-models.json").write_text(json.dumps(result,indent=2))
