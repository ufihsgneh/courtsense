"""Compile timestamped replay answers without starting web, vision or speech models."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.answer_bank import generate_library
if __name__=='__main__':print(json.dumps(generate_library(),ensure_ascii=False,indent=2))
