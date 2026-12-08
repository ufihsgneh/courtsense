import {useEffect,useRef,useState} from 'react';
import {ArrowUp,AudioLines,ChevronRight,CornerDownLeft,LoaderCircle,Mic,Pencil,Square,Volume2,X} from 'lucide-react';
import {api,fmt} from './types';
import type {Answer,Clip,EventItem,Mode} from './types';

type Context={time:number;eventId?:string};
type Message={id:string;role:'user'|'assistant';text:string;eventId?:string;time?:number;voice?:boolean;answer?:Answer;context?:Context};
type Props={clip:Clip;event:EventItem|null;mode:Mode;video:React.RefObject<HTMLVideoElement>;sessionId:string;onSelect:(id:string)=>void;onRule:(id:string)=>void;onLog:(action:string,payload?:object,at?:number)=>void};

export default function ChatPanel({clip,event,mode,video,sessionId,onSelect,onRule,onLog}:Props){
 const [messages,setMessages]=useState<Message[]>([]),[draft,setDraft]=useState(''),[busy,setBusy]=useState(false),[recording,setRecording]=useState(false),[transcribing,setTranscribing]=useState(false),[error,setError]=useState('');
 const [recordSeconds,setRecordSeconds]=useState(0),[editing,setEditing]=useState(false);
 const pinned=useRef<Context|null>(null),epoch=useRef(0),recorder=useRef<MediaRecorder|null>(null),end=useRef<HTMLDivElement>(null),timer=useRef<ReturnType<typeof setTimeout>>(),ticker=useRef<ReturnType<typeof setInterval>>();
 const savedVolume=useRef<number|null>(null),latest=useRef({event,clip,mode});latest.current={event,clip,mode};

 function restoreVolume(){if(savedVolume.current!==null&&video.current){video.current.volume=savedVolume.current;savedVolume.current=null;}}
 useEffect(()=>{epoch.current+=1;setMessages([]);setDraft('');setBusy(false);setError('');setRecording(false);setTranscribing(false);pinned.current=null;restoreVolume();return()=>{epoch.current+=1;clearTimeout(timer.current);clearInterval(ticker.current);if(recorder.current?.state==='recording')recorder.current.stop();recorder.current?.stream.getTracks().forEach(t=>t.stop());restoreVolume();};},[clip.video_id]);
 useEffect(()=>{end.current?.scrollIntoView({block:'nearest',behavior:'smooth'});},[messages,busy,transcribing]);

 function capture():Context{return {time:video.current?.currentTime||0,eventId:latest.current.event?.event_id};}
 async function send(text=draft,context=pinned.current||capture(),voice=false,chosen?:string,addUser=true){
  if(!text.trim()||busy)return;
  const generation=epoch.current;setBusy(true);setError('');setDraft('');setEditing(false);pinned.current=null;
  if(addUser)setMessages(items=>[...items,{id:crypto.randomUUID(),role:'user',text,eventId:chosen||context.eventId,time:context.time,context,voice}]);
  try{
   const answer=await api<Answer>(`/ask?video_id=${clip.video_id}&session_id=${sessionId}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,current_event_id:chosen||context.eventId,asked_at_video_time:context.time,mode:latest.current.mode,conversation:messages.slice(-8).map(m=>({role:m.role,content:m.text}))})});
   if(generation!==epoch.current)return;
   setMessages(items=>[...items,{id:crypto.randomUUID(),role:'assistant',text:answer.text,eventId:answer.event_id||undefined,time:context.time,answer,context}]);
   if(answer.animation)onRule(answer.animation);
  }catch(e){if(generation===epoch.current){setError((e as Error).message);setDraft(text);pinned.current=context;}}
  finally{if(generation===epoch.current)setBusy(false);}
 }

 async function record(){
  if(recorder.current?.state==='recording'){recorder.current.stop();return;}
  if(!navigator.mediaDevices?.getUserMedia){setError('请通过 localhost 或 HTTPS 打开页面以使用麦克风。');return;}
  const generation=epoch.current,context=capture();setError('');
  try{
   const stream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
   if(generation!==epoch.current){stream.getTracks().forEach(t=>t.stop());return;}
   if(video.current){savedVolume.current=video.current.volume;video.current.volume=Math.min(.08,video.current.volume);}
   const media=new MediaRecorder(stream),chunks:BlobPart[]=[];recorder.current=media;setRecording(true);setRecordSeconds(0);onLog('record_start',{},context.time);
   ticker.current=setInterval(()=>setRecordSeconds(old=>old+1),1000);
   media.ondataavailable=e=>{if(e.data.size)chunks.push(e.data);};
   media.onstop=async()=>{
    clearInterval(ticker.current);clearTimeout(timer.current);stream.getTracks().forEach(t=>t.stop());restoreVolume();
    if(generation!==epoch.current)return;
    setRecording(false);setTranscribing(true);
    const form=new FormData();form.append('audio',new Blob(chunks,{type:media.mimeType}),'question.webm');
    try{
     const result=await api<{text:string;elapsed_ms:number}>('/transcribe',{method:'POST',body:form});
     if(generation!==epoch.current)return;
     if(result.text.trim()){onLog('transcription',{text:result.text,elapsed_ms:result.elapsed_ms},context.time);await send(result.text,context,true);}
     else setError('没有听清，请再说一次。');
    }catch(e){if(generation===epoch.current)setError((e as Error).message);}
    finally{if(generation===epoch.current)setTranscribing(false);}
   };
   media.start();timer.current=setTimeout(()=>{if(media.state==='recording')media.stop();},20000);
  }catch{if(generation===epoch.current){restoreVolume();setRecording(false);setError('麦克风未开启。请允许录音，或直接输入问题。');}}
 }

 const quick=event?['为什么这样判','为什么罚球','谁的球']:['什么是投篮犯规','阻挡和撞人怎么区分'];
 return <section className="chat-panel" aria-label="判罚问答">
  <div className="chat-heading"><div><AudioLines size={17}/><h3>问问刚才那一球</h3></div><span>语音 / 文字</span></div>
  <div className="chat-scroll" aria-live="polite">
   {!messages.length&&<div className="chat-start"><p>{event?'围绕这次判罚提问':'也可以直接询问篮球规则'}</p><div className="quick-grid">{quick.map(q=><button key={q} onClick={()=>void send(q,capture())}>{q}<ChevronRight size={13}/></button>)}</div></div>}
   {messages.map((m,index)=><div key={m.id} className={'message '+m.role}>
    {m.role==='assistant'&&<div className="message-label">判罚解读{m.eventId&&<button onClick={()=>onSelect(m.eventId!)}>{fmt(m.time||0)}<ChevronRight size={11}/></button>}</div>}
    <div className="message-body">{m.text}</div>
    {m.role==='user'&&m.voice&&<button className="transcript-edit" onClick={()=>{setDraft(m.text);pinned.current=m.context||null;setEditing(true);}}><Pencil size={11}/>修改识别文字</button>}
    {m.answer?.needs_event_selection&&m.answer.candidates.map(c=><button className="answer-choice" key={c.event_id} disabled={busy} onClick={()=>{onSelect(c.event_id);void send(messages[index-1]?.text||'为什么这样判',m.context||capture(),false,c.event_id,false);}}>{fmt(c.start_time)} {c.title}<ChevronRight size={12}/></button>)}
    {m.role==='assistant'&&<div className="message-tools"><div>{m.answer?.sources?.map(s=><a key={s.url} href={s.url} target="_blank" rel="noreferrer">{s.label} ↗</a>)}</div><button className="icon-btn" title="朗读回答" onClick={()=>{speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(m.text);utterance.lang='zh-CN';speechSynthesis.speak(utterance);onLog('read_answer');}}><Volume2 size={14}/></button></div>}
   </div>)}
   {(busy||transcribing)&&<div className="chat-thinking"><LoaderCircle className="spin" size={14}/>{transcribing?'正在识别语音':'正在组织讲解'}</div>}
   <div ref={end}/>
  </div>
  <div className="chat-compose">
   {event&&<div className="context-chip"><span>{fmt(event.start_time)}</span><span>{event.title}</span></div>}
   {error&&<div className="chat-error" role="alert">{error}<button onClick={()=>setError('')} title="关闭提示"><X size={13}/></button></div>}
   {editing&&<div className="edit-caption"><Pencil size={12}/>修改后重新发送，仍关联原事件<button onClick={()=>{setDraft('');setEditing(false);pinned.current=null;}}><X size={12}/></button></div>}
   <div className={'composer '+(recording?'is-recording':'')}>
    {recording?<div className="recording-state"><span className="record-dot"/><AudioLines size={23}/><span>正在聆听</span><strong>{fmt(recordSeconds)}</strong></div>:<textarea rows={2} aria-label="输入问题" value={draft} placeholder={event?'为什么这次要罚球？':'问一个篮球规则问题…'} onFocus={()=>{if(!pinned.current)pinned.current=capture();}} onChange={e=>setDraft(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();void send();}}}/>}
    <div className="composer-actions"><button className={'icon-btn microphone '+(recording?'active':'')} title={recording?'结束录音':'语音提问'} aria-label={recording?'结束录音':'语音提问'} onClick={record} disabled={busy||transcribing}>{recording?<Square size={17}/>:<Mic size={19}/>}</button><span>{recording?'比赛音量已降低':editing?'可修改识别文字':''}</span>{draft&&<button className="icon-btn" title="清空问题" onClick={()=>{setDraft('');pinned.current=null;setEditing(false);}}><X size={14}/></button>}<button className="send-question" title="发送问题" disabled={!draft.trim()||busy||recording||transcribing} onClick={()=>void send()}>{busy?<LoaderCircle className="spin" size={17}/>:<ArrowUp size={18}/>}</button></div>
   </div><div className="compose-meta"><span><CornerDownLeft size={10}/>发送</span><span>{messages.length?`${messages.filter(m=>m.role==='assistant').length} 条解读`:''}</span></div>
  </div>
 </section>;
}
