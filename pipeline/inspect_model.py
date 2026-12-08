"""Print an unconstrained visual description to diagnose model inputs."""
import argparse
import json
import sys
from pathlib import Path

import torch
from PIL import Image
from transformers import AutoProcessor, AutoModelForImageTextToText

parser = argparse.ArgumentParser()
parser.add_argument("image")
parser.add_argument("model")
args = parser.parse_args()
model = AutoModelForImageTextToText.from_pretrained(args.model, torch_dtype=torch.bfloat16,
    device_map="cuda:0", attn_implementation="sdpa", local_files_only=True)
processor = AutoProcessor.from_pretrained(args.model, local_files_only=True)
image = Image.open(args.image).convert("RGB")
image.thumbnail((960, 720))
content = [{"type": "image", "image": image}, {"type": "text", "text": "这张篮球画面是在罚球、正常攻防、还是其他状态？根据球员站位与持球者位置回答，说明可见依据。不要根据记分牌存在就推断正在正常攻防。"}]
text = processor.apply_chat_template([{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True)
inputs = processor(text=[text], images=[image], return_tensors="pt").to(model.device)
print("INPUT", {k:list(v.shape) for k,v in inputs.items() if hasattr(v,"shape")}, flush=True)
with torch.inference_mode():
    output = model.generate(**inputs, max_new_tokens=450, do_sample=False)
print(processor.batch_decode(output[:, inputs.input_ids.shape[1]:], skip_special_tokens=True)[0], flush=True)
