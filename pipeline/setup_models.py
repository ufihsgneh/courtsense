"""Download local model assets without API keys."""

import argparse
import os
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")


def main():
    from huggingface_hub import snapshot_download
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=["vision", "speech"])
    args = parser.parse_args()
    if args.kind == "vision":
        path = snapshot_download("Qwen/Qwen3-VL-4B-Instruct", max_workers=2)
        (ROOT / "generated" / "model-path.txt").write_text(path)
        (ROOT / "generated" / "model-info.json").write_text(json.dumps({"name":"Qwen3-VL-4B-Instruct","repository":"Qwen/Qwen3-VL-4B-Instruct","runtime":"local Transformers"}))
    else:
        path = snapshot_download("Systran/faster-whisper-small", local_dir=ROOT / "models" / "faster-whisper-small",
            allow_patterns=["model.bin", "config.json", "tokenizer.json", "vocabulary.*", "preprocessor_config.json"], max_workers=2)
    print(path)


if __name__ == "__main__":
    main()
