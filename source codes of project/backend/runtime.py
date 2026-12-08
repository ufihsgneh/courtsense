"""Safe default: no GPU or generative model in the playback process."""
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def profile():
    value = os.environ.get('COURTSENSE_PROFILE', 'lightweight')
    if value not in ('lightweight', 'full'):
        raise ValueError('COURTSENSE_PROFILE must be lightweight or full')
    return value

def lightweight():
    return profile() == 'lightweight'

def speech_settings():
    light = lightweight()
    name = 'small' if light else 'large-v3'
    device='cpu' if light else os.environ.get('SPEECH_DEVICE','cuda')
    return {'device_index':0 if device=='cpu' else int(os.environ.get('SPEECH_GPU','0')),'name':name,'path':ROOT/'models'/f'faster-whisper-{name}',
            'device':'cpu' if light else os.environ.get('SPEECH_DEVICE','cuda'),
            'compute_type':'int8' if light else ('int8' if os.environ.get('SPEECH_DEVICE')=='cpu' else 'float16'),
            'threads':max(1,min(4,int(os.environ.get('SPEECH_THREADS','2' if light else '4'))))}
