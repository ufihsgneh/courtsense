"""Lazy CPU/INT8 small speech by default. Full GPU speech is explicit opt-in."""
import os
import threading
import time
from .runtime import speech_settings,lightweight

LOCK=threading.Lock()
# One active utterance and one waiting request, not an unlimited inference queue.
SLOTS=threading.BoundedSemaphore(2)
MODEL=None
ERROR=None
PROMPT='篮球比赛。为什么犯规？为什么罚球？谁的球？投篮犯规，进攻犯规，阻挡，撞人，走步，球权，裁判手势。'
ENGLISH_PROMPT='Basketball replay. Why was that a foul? How many free throws? Who has possession? What rule applies? Show the referee signal. Explain it simply. Who am I looking at? What is this player doing? Follow this player. Stop following. Replay this player last event. What just happened?'

class BusyError(RuntimeError):pass

def settings():return speech_settings()

def load():
    global MODEL,ERROR
    with LOCK:
        if MODEL is not None:return MODEL
        try:
            config=settings()
            if lightweight():
                for name in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
                    os.environ[name]=str(config['threads'])
            from faster_whisper import WhisperModel
            MODEL=WhisperModel(str(config['path']),device=config['device'],
                device_index=config['device_index'],compute_type=config['compute_type'],
                cpu_threads=config['threads'],num_workers=1,local_files_only=True)
            ERROR=None
            return MODEL
        except Exception as exc:ERROR=str(exc);raise

def transcribe(path,language=None):
    if not SLOTS.acquire(blocking=False):raise BusyError('Speech queue is full')
    start=time.perf_counter()
    try:
        model=load()
        with LOCK:
            # The interface uses English questions. Pipelines can explicitly request another language.
            language=language or os.environ.get('SPEECH_LANGUAGE','en' if lightweight() else None)
            segments,info=model.transcribe(str(path),language=language,beam_size=3,
                initial_prompt=PROMPT if language=='zh' else ENGLISH_PROMPT if lightweight() else None,
                condition_on_previous_text=False,vad_filter=True,
                vad_parameters={'min_silence_duration_ms':300,'min_speech_duration_ms':160,'speech_pad_ms':160},
                no_speech_threshold=.6,compression_ratio_threshold=2.4,log_prob_threshold=-1.0)
            items=[{'start':s.start,'end':s.end,'text':s.text.strip(),'avg_logprob':s.avg_logprob} for s in segments]
        detected=info.language
        text=''.join(s['text'] for s in items) if detected=='zh' else ' '.join(s['text'] for s in items)
        config=settings()
        return {'text':text,'segments':items,'elapsed_ms':round((time.perf_counter()-start)*1000),
            'model':'Whisper '+config['name'],'device':config['device'],'compute_type':config['compute_type'],'language':detected}
    finally:SLOTS.release()
