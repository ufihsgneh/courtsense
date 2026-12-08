import { useEffect, useRef, useState } from 'react';
import { AudioLines, Mic, Square } from 'lucide-react';

export type VoiceQuestion = 'why_foul' | 'free_throws' | 'possession' | 'rule' | 'signal' | 'simple' | 'who_focused' | 'doing_focused' | 'follow' | 'unfollow' | 'replay_focused' | 'recap';

export const QUESTIONS: { id: VoiceQuestion; display: string; patterns: string[] }[] = [
  { id: 'recap', display: 'What just happened?', patterns: ['what just happened','刚才发生了什么'] },
  { id: 'why_foul', display: 'Why was that a foul?', patterns: ['why foul', 'why was that a foul', 'why was this a foul', 'explain this call', 'why the foul', 'wei shen me fan gui', '为什么犯规', '为什么这样判'] },
  { id: 'free_throws', display: 'How many free throws?', patterns: ['how many free throws', 'free throws', 'why free throws', 'ji ci fa qiu', '为什么罚球', '几次罚球'] },
  { id: 'possession', display: 'Who has possession?', patterns: ['who has possession', 'whose ball', 'who gets the ball', 'shui de qiu', '谁的球', '球权'] },
  { id: 'rule', display: 'What rule applies?', patterns: ['what rule', 'which rule', 'shen me gui ze', '什么规则', '规则是什么'] },
  { id: 'signal', display: 'Show the referee signal.', patterns: ['referee signal', 'show the signal', 'what signal', 'cai pan shou shi', '裁判手势', '什么手势'] },
  { id: 'simple', display: 'Explain it simply.', patterns: ['explain it simply', 'explain simply', 'simpler', 'i do not understand', 'jian dan', '简单一点', '没听懂'] },
  { id: 'who_focused', display: 'Who am I looking at?', patterns: ['who am i looking at', 'who is this', 'who am i watching', '这是谁'] },
  { id: 'doing_focused', display: 'What is this player doing?', patterns: ['what is this player doing', 'what is he doing', 'what are they doing', '他在做什么'] },
  { id: 'follow', display: 'Follow this player.', patterns: ['follow this player', 'follow him', 'follow this person', '跟随他'] },
  { id: 'unfollow', display: 'Stop following.', patterns: ['stop following', 'unlock player', 'stop follow', '停止跟随'] },
  { id: 'replay_focused', display: 'Replay this player’s last event.', patterns: ['replay this player', 'replay his last event', 'replay last event', '回看这个人'] },
];

function normalize(value: string) {
  return value.toLowerCase().replace(/[.,?!，。？！]/g, '').replace(/\s+/g, ' ').trim();
}

function matchQuestion(transcript: string) {
  const text = normalize(transcript);
  return QUESTIONS.find(question => text===normalize(question.display)||question.patterns.some(pattern => text.includes(normalize(pattern))));
}

type Props = {
  active: boolean;
  onStatus: (status: string) => void;
  onMatch: (question: VoiceQuestion, display: string, transcript: string) => void;
  onSpeechActive?: (active: boolean) => void;
};

export default function VoiceControl({ active, onStatus, onMatch, onSpeechActive }: Props) {
  const [listening, setListening] = useState(false);
  const [last, setLast] = useState('');
  const [processing,setProcessing]=useState(false),[capturing,setCapturing]=useState(false);
  const stream = useRef<MediaStream | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<BlobPart[]>([]);
  const recording = useRef(false);
  const silence = useRef(0);
  const context = useRef<AudioContext | null>(null);
  const timer = useRef<number>();
  const pending = useRef(false);
  const startedAt = useRef(0);
  const callbacks = useRef({ onMatch, onStatus, onSpeechActive });
  callbacks.current = { onMatch, onStatus, onSpeechActive };

  useEffect(() => {
    if (!active) {setListening(false);callbacks.current.onStatus('Microphone off');return;}
    let cancelled = false;
    async function start() {
      try {
        const media = await navigator.mediaDevices.getUserMedia({
          audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
        });
        if (cancelled) {
          media.getTracks().forEach(track => track.stop());
          return;
        }
        stream.current = media;
        context.current = new (window.AudioContext || (window as unknown as {webkitAudioContext:typeof AudioContext}).webkitAudioContext)();
        await context.current.resume();
        const source = context.current.createMediaStreamSource(media);
        const analyser = context.current.createAnalyser();
        analyser.fftSize = 512;
        source.connect(analyser);
        const samples = new Uint8Array(analyser.fftSize);
        const mime=['audio/webm;codecs=opus','audio/mp4','audio/webm'].find(type=>MediaRecorder.isTypeSupported(type));
        recorder.current = new MediaRecorder(media,mime?{mimeType:mime}:undefined);
        recorder.current.ondataavailable = event => { if (event.data.size) chunks.current.push(event.data); };
        recorder.current.onstop = async () => {
          const audio = new Blob(chunks.current, { type: recorder.current?.mimeType || 'audio/webm' });
          chunks.current = [];
          recording.current = false;
          setCapturing(false);
          callbacks.current.onSpeechActive?.(false);
          if(cancelled)return;
          setProcessing(true);
          pending.current=true;
          if (audio.size > 1200) {
            const form = new FormData();
            form.append('audio', audio, audio.type.includes('mp4')?'question.m4a':'question.webm');
            try {
              const response = await fetch('/api/transcribe', { method: 'POST', body: form });
              if(!response.ok){const failure=await response.json().catch(()=>({}));throw new Error(failure.detail||'Speech recognition unavailable');}
              const result = await response.json();
              if(cancelled)return;
              const transcript = String(result.text || '').trim();
              if (transcript) {
                setLast(transcript);
                const question = matchQuestion(transcript);
                if (question) callbacks.current.onMatch(question.id, question.display, transcript);
                else callbacks.current.onStatus('Fixed question not recognized');
              }
            } catch (error) {
              callbacks.current.onStatus(error instanceof Error?error.message:'Speech processing failed');
            }
          }
          pending.current=false;
          setProcessing(false);
          if(!cancelled)setListening(true);
        };
        setListening(true);
        callbacks.current.onStatus('Always listening for fixed questions');
        timer.current = window.setInterval(() => {
          analyser.getByteTimeDomainData(samples);
          let sum = 0;
          for (const value of samples) sum += (value - 128) ** 2;
          const rms = Math.sqrt(sum / samples.length) / 128;
          if (!recording.current && !pending.current && rms > 0.035 && recorder.current?.state === 'inactive') {
            recording.current = true;
            setCapturing(true);
            startedAt.current=performance.now();
            silence.current = 0;
            callbacks.current.onSpeechActive?.(true);
            recorder.current.start();
          } else if (recording.current) {
            silence.current = rms < 0.018 ? silence.current + 100 : 0;
            if ((silence.current > 650||performance.now()-startedAt.current>12000) && recorder.current?.state === 'recording') recorder.current.stop();
          }
        }, 100);
      } catch (error) {
        callbacks.current.onStatus(error instanceof Error && error.name === 'NotAllowedError' ? 'Microphone denied' : 'Microphone unavailable');
      }
    }
    void start();
    return () => {
      cancelled = true;
      pending.current=false;
      setProcessing(false);setCapturing(false);
      callbacks.current.onSpeechActive?.(false);
      window.clearInterval(timer.current);
      if (recorder.current?.state === 'recording') recorder.current.stop();
      stream.current?.getTracks().forEach(track => track.stop());
      void context.current?.close();
      setListening(false);
    };
  }, [active]);

  return (
    <div className="voice-state" aria-live="polite">
      {listening ? <AudioLines size={15} /> : <Mic size={15} />}
      <span>{processing?'Recognizing…':capturing?'Listening…':listening ? 'Always listening' : 'Voice off'}</span>
      {recording.current && <Square size={10} />}
      {last && <small>{last}</small>}
    </div>
  );
}
