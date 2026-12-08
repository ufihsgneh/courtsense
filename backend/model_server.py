"""Loopback-only shared local inference worker for text and referee crops."""
import os
import re
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import torch
from fastapi import FastAPI, HTTPException
from PIL import Image
from pydantic import BaseModel, Field
from transformers import AutoModelForImageTextToText, AutoProcessor

ROOT = Path(__file__).resolve().parents[1]
LOCK = threading.Lock()
MODEL = None
PROCESSOR = None


@asynccontextmanager
async def lifespan(app):
    global MODEL, PROCESSOR
    model_path = (ROOT / "generated" / "vision-model-path.txt").read_text().strip()
    MODEL = AutoModelForImageTextToText.from_pretrained(model_path, dtype=torch.bfloat16,
        device_map="cuda:0", attn_implementation="sdpa", local_files_only=True)
    MODEL.eval()
    PROCESSOR = AutoProcessor.from_pretrained(model_path, local_files_only=True,
        min_pixels=256*32*32, max_pixels=1024*32*32)
    yield


app = FastAPI(lifespan=lifespan)


class GenerateRequest(BaseModel):
    system: str = Field(max_length=12000)
    prompt: str = Field(max_length=20000)
    max_tokens: int = Field(default=384, ge=32, le=768)


class VisualRequest(BaseModel):
    images: list[str] = Field(min_length=1, max_length=8)
    prompt: str = Field(max_length=6000)
    max_tokens: int = Field(default=320, ge=32, le=768)


def generate(messages, images=None, max_tokens=384):
    with LOCK:
        text = PROCESSOR.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        kwargs = {"text": [text], "return_tensors": "pt"}
        if images:
            kwargs["images"] = images
        inputs = PROCESSOR(**kwargs).to(MODEL.device)
        with torch.inference_mode():
            output = MODEL.generate(**inputs, max_new_tokens=max_tokens, do_sample=False)
        decoded = PROCESSOR.batch_decode(output[:, inputs.input_ids.shape[1]:], skip_special_tokens=True)[0]
        return re.sub(r"<think>.*?</think>", "", decoded, flags=re.S).strip()


@app.get("/health")
def health():
    return {"ready": MODEL is not None, "model": "Qwen3-VL-8B-Instruct", "device": os.environ.get("CUDA_VISIBLE_DEVICES")}


@app.post("/generate")
def text(request: GenerateRequest):
    return {"text": generate([{"role": "system", "content": request.system},
                              {"role": "user", "content": request.prompt}], max_tokens=request.max_tokens)}


@app.post("/describe")
def describe(request: VisualRequest):
    images = []
    for name in request.images:
        path = Path(name).resolve()
        if not path.is_relative_to((ROOT / "generated").resolve()):
            raise HTTPException(400, "Image must be in project generated assets")
        image = Image.open(path).convert("RGB")
        image.thumbnail((1280, 960))
        images.append(image)
    content = [{"type": "image", "image": image} for image in images]
    content.append({"type": "text", "text": request.prompt})
    return {"text": generate([{"role": "user", "content": content}], images, request.max_tokens)}
