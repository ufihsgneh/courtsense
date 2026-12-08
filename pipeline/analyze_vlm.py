"""Cache timestamped observations from a local visual model."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import torch
from PIL import Image
from transformers import AutoProcessor, AutoModelForImageTextToText

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.schemas import Event

PROMPT = '''观察这张时间为 {times} 秒的篮球画面，只判断能直接看见的姿态和站位。
event 只能选 none、free_throw、blocking、player_control_foul、foul_signal。
free_throw：全景中投篮者在罚球线，其他球员沿禁区两侧列位，准备或进行罚球。
blocking：必须看清裁判双手置髋的标准阻挡信号。
player_control_foul：必须看清裁判握拳击向另一只手掌的撞人信号。
foul_signal：裁判明显举起握拳手臂，但具体类型不明。
普通投篮、发球、人物特写、球员叉腰、裁判普通指方向都选 none。
不要判断计时器是否运行，也不推断罚球原因、球队或球权。
只输出 JSON：{{"event":"所选英文类型","evidence":"中文描述可见依据","referee_signal":"裁判具体动作或未看清"}}'''


def parse_json(raw):
    decoder = json.JSONDecoder()
    for i, ch in enumerate(raw):
        if ch == "{":
            try:
                result, _ = decoder.raw_decode(raw[i:])
                if isinstance(result, dict):
                    return result
            except json.JSONDecodeError:
                pass
    raise ValueError("Model did not return a JSON object")


def ask(model, processor, frames, times):
    index = len(frames) // 2
    prompt = PROMPT.format(times=f"{times[index]:.1f}")
    content = [{"type": "image", "image": frames[index]}]
    content.append({"type": "text", "text": prompt})
    text = processor.apply_chat_template([{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True)
    inputs = processor(text=[text], images=[frames[index]], return_tensors="pt").to(model.device)
    with torch.inference_mode():
        generated = model.generate(**inputs, max_new_tokens=280, do_sample=False)
    raw = processor.batch_decode(generated[:, inputs.input_ids.shape[1]:], skip_special_tokens=True)[0]
    observation = parse_json(raw)
    observation["event_time"] = times[index]
    return raw, observation


def sample(cap, start, end, fps):
    frames, times = [], []
    t = start
    while t < end - 0.05:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, frame = cap.read()
        if ok:
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            image.thumbnail((640, 384))
            frames.append(image)
            times.append(t)
        t += 1 / fps
    return frames, times


def run(video, model, processor, model_path, window=6, sample_fps=1, force=False):
    video_id = video.stem
    cap = cv2.VideoCapture(str(video))
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / max(1, cap.get(cv2.CAP_PROP_FPS))
    if duration <= 0:
        raise ValueError(f"Cannot decode {video}")
    cache = ROOT / "generated" / "analysis" / video_id
    cache.mkdir(parents=True, exist_ok=True)
    config = {"model": str(model_path), "modality": "focused-single-frame", "prompt": hashlib.sha256(PROMPT.encode()).hexdigest(),
              "window": window, "sample_fps": sample_fps, "size": video.stat().st_size}
    fingerprint = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:12]
    events, phases, errors = [], [], []
    start = 0.0
    previous_kind, previous_time = None, -100
    while start < duration - 0.1:
        end = min(duration, start + window)
        cache_path = cache / f"{fingerprint}_{start:07.2f}.json"
        try:
            if cache_path.exists() and not force:
                saved = json.loads(cache_path.read_text())
                obs = saved["observation"]
            else:
                frames, times = sample(cap, start, end, sample_fps)
                if not frames:
                    raise ValueError("No decodable frames")
                raw, obs = ask(model, processor, frames, times)
                saved = {"start": start, "end": end, "raw": raw, "observation": obs, "config": config}
                cache_path.write_text(json.dumps(saved, ensure_ascii=False, indent=2))
            phase = obs.get("phase", "unknown")
            if phase not in ("live_play", "dead_ball", "free_throw", "unknown"):
                phase = "unknown"
            phases.append({"start_time": start, "end_time": end, "phase": phase})
            kind = obs.get("event", "none")
            if kind in ("blocking", "player_control_foul", "foul_signal", "free_throw", "stoppage"):
                t = max(start, min(end - 0.01, float(obs.get("event_time", start))))
                # A sustained signal or stoppage is one observation episode.
                if kind == previous_kind and t - previous_time < window + 4:
                    events[-1]["end_time"] = end
                    previous_time = t
                else:
                    event = Event(
                        event_id=f"{video_id}_event{len(events)+1:02d}", video_id=video_id,
                        start_time=t, end_time=end, gesture_type=kind, status="provisional",
                        evidence=[str(obs.get("evidence", "画面证据尚不足")), str(obs.get("referee_signal", "未看清"))],
                        missing_information=[str(s) for s in obs.get("missing_information", [])] + ["模型观察未经人工核验"],
                        source=str(model.config.model_type) + "/local", evidence_time=t,
                    )
                    events.append(event.model_dump())
                    previous_kind, previous_time = kind, t
            else:
                previous_kind = None
            print(json.dumps({"video": video_id, "window": [start, end], "observation": obs}, ensure_ascii=False), flush=True)
        except Exception as exc:
            if isinstance(exc, torch.cuda.OutOfMemoryError):
                raise
            errors.append({"start": start, "error": str(exc)})
            phases.append({"start_time": start, "end_time": end, "phase": "unknown"})
            print(json.dumps(errors[-1]), flush=True)
        start = end
    cap.release()
    out = ROOT / "generated" / "events"
    out.mkdir(parents=True, exist_ok=True)
    for suffix, data in [("events", events), ("phases", phases), ("errors", errors)]:
        path = out / f"{video_id}.{suffix}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        tmp.replace(path)
    print(f"DONE {video_id}: {len(events)} events; {len(errors)} failed windows", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", nargs="+", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--window", type=float, default=6)
    parser.add_argument("--sample-fps", type=float, default=1)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.window <= 0 or args.sample_fps <= 0:
        parser.error("window and sample-fps must be positive")
    print("Loading local model", flush=True)
    model = AutoModelForImageTextToText.from_pretrained(args.model, torch_dtype=torch.bfloat16,
        device_map="cuda:0", attn_implementation="sdpa", local_files_only=True)
    model.eval()
    processor = AutoProcessor.from_pretrained(args.model, min_pixels=512*28*28, max_pixels=512*28*28, local_files_only=True)
    for video in args.video:
        run(Path(video), model, processor, args.model, args.window, args.sample_fps, args.force)


if __name__ == "__main__":
    main()
