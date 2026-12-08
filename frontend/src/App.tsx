import {useCallback,useEffect,useMemo,useRef,useState} from 'react';
import {Activity,BookOpen,ChevronDown,ChevronLeft,ChevronRight,Eye,Film,HelpCircle,Info,Maximize,Mic,MicOff,Minus,Pause,Play,RotateCcw,ScanLine,Volume2,VolumeX,X} from 'lucide-react';
import EyeTracking from './EyeTracking';
import {useViewingMetrics,viewerIdentity} from './useViewingMetrics';
import {EMPTY_GAZE,personPrecisionLimit} from './gaze';
import {linkedRule} from './ruleLink';
import {usePeople} from './usePeople';
import {usePlayback,fullScreen} from './playback';
import {matchPerson,SelectionMachine,personAt,nearestFrame} from './selection';
import {videoRect} from './gaze';
import {linkedEvent,recentEvent,snapshot} from './context';
import type {FocusContext} from './context';
import type {GazeState} from './gaze';
import RefereeOverlay from './RefereeOverlay';
import GestureAnimation from './GestureAnimation';
import PersonOverlay from './PersonOverlay';
import RuleScene from './RuleScene';
import VoiceControl,{QUESTIONS} from './VoiceControl';
import type {VoiceQuestion} from './VoiceControl';
import {api,fmt} from './types';
import type {Answer,Clip,EventItem,GestureData,Mode,PersonData,TrackedPerson,Rule} from './types';

type Dock='rule'|'signal'|'info'|null;
const EMPTY_SIGNALS:GestureData={fps:4,frames:[],episodes:[]};
export default function App(){
 const [clips,setClips]=useState<Clip[]>([]),[clipId,setClipId]=useState(''),[events,setEvents]=useState<EventItem[]>([]),[rules,setRules]=useState<Rule[]>([]),[gestures,setGestures]=useState<GestureData>(EMPTY_SIGNALS),[people,setPeople]=useState<PersonData|null>(null);
 const [time,setTime]=useState(0),[playing,setPlaying]=useState(false),[seeking,setSeeking]=useState(false),[muted,setMuted]=useState(false),[rate,setRate]=useState(1),[selected,setSelected]=useState<string|null>(null),[prompt,setPrompt]=useState<string|null>(null);
 const [mode,setMode]=useState<Mode>('timing_aware'),[dock,setDock]=useState<Dock>(null),[minimized,setMinimized]=useState(false),[ruleId,setRuleId]=useState('contact'),[libraryOpen,setLibraryOpen]=useState(false),[helpOpen,setHelpOpen]=useState(false),[eyeOpen,setEyeOpen]=useState(false);
 const [eyeActive,setEyeActive]=useState(false),[voiceActive,setVoiceActive]=useState(false),[gaze,setGaze]=useState<GazeState>(EMPTY_GAZE),[voiceStatus,setVoiceStatus]=useState('Microphone off'),[outline,setOutline]=useState(true),[autoPause,setAutoPause]=useState(true);
 const [answer,setAnswer]=useState<Answer|null>(null),[answerOpen,setAnswerOpen]=useState(false),[asking,setAsking]=useState(false),[transcript,setTranscript]=useState(''),[error,setError]=useState(''),[focusedPerson,setFocusedPerson]=useState<TrackedPerson|null>(null),[roleVisible,setRoleVisible]=useState(false),[followed,setFollowed]=useState<string|null>(null);
 const [gazeOptions,setGazeOptions]=useState({highlight:true,labels:true,guidance:false,matching:'probabilistic' as 'probabilistic'|'point'}),[focusStatus,setFocusStatus]=useState('No person selected');
 const selector=useRef(new SelectionMachine()),missing=useRef(0);
 const [correcting,setCorrecting]=useState(false),[reported,setReported]=useState<string|null>(null),[assistanceEnabled,setAssistanceEnabled]=useState(false);
 const [viewer]=useState(viewerIdentity);
 const lastQuestionContext=useRef<FocusContext|null>(null);
 const video=useRef<HTMLVideoElement>(null),stage=useRef<HTMLDivElement>(null),session=useRef(viewer.session_id),seen=useRef(new Set<string>()),epoch=useRef(0),busy=useRef(false),originalVolume=useRef<number|null>(null),speechContext=useRef<FocusContext|null>(null),pendingSeek=useRef<number|null>(null),personPoint=useRef<{videoX:number;videoY:number}|null>(null),selection=useRef({candidate:null as string|null,since:0,blank:0});
 useViewingMetrics(video,clipId,assistanceEnabled,mode,viewer);
 const clip=clips.find(c=>c.video_id===clipId),event=events.find(e=>e.event_id===selected)||null,callPrompt=events.find(e=>e.event_id===prompt);
 const currentEvent=[...events].reverse().find(e=>time>=e.start_time&&time<=Math.max(e.end_time,e.start_time+5));
 const nearestSignal=useMemo(()=>{
  const pivot=event?.start_time??time;
  return [...gestures.episodes].filter(s=>s.call_moment===true&&(event!==null||(s.frame_time??s.start_time)<=time+.1)).sort((a,b)=>Math.abs((a.frame_time??a.start_time)-pivot)-Math.abs((b.frame_time??b.start_time)-pivot))[0]||null;
 },[event,time,gestures]);
 useEffect(()=>{if(assistanceEnabled&&currentEvent){setRuleId(linkedRule(currentEvent));setSelected(currentEvent.event_id);}},[assistanceEnabled,currentEvent?.event_id]);
 useEffect(()=>{if(dock==='rule')setRuleId(linkedRule(event));},[dock,selected,clipId]);
 const currentSignal=gestures.episodes.find(s=>s.call_moment===true&&time>=s.start_time&&time<s.end_time);
 const latest=useRef({clipId,event,time,mode,events,gestures,people,autoPause,focusedPerson,gaze,assistanceEnabled,dock,eyeOpen,followed,gazeOptions});latest.current={clipId,event,time,mode,events,gestures,people,autoPause,focusedPerson,gaze,assistanceEnabled,dock,eyeOpen,followed,gazeOptions};
 const log=useCallback((action:string,payload:object={},at?:number)=>{
  const state=latest.current;if(!state.clipId)return;
  void api('/logs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id:session.current,video_id:state.clipId,mode:state.mode,video_time:at??video.current?.currentTime??state.time,action,payload})}).catch(()=>{});
 },[]);
 useEffect(()=>{let active=true;Promise.all([api<Clip[]>('/videos'),api<Rule[]>('/rules')]).then(([c,r])=>{if(active){setClips(c);setRules(r);setClipId(c.find(v=>v.available)?.video_id||'');}}).catch(e=>setError(e.message));return()=>{active=false;};},[]);
 const {playPause,onMediaError}=usePlayback(video,clip,setError);
 const analysisPeople=usePeople(assistanceEnabled?clipId:'',time);
 useEffect(()=>{setPeople(analysisPeople);},[analysisPeople]);
 useEffect(()=>{
  if(!clipId)return;const generation=++epoch.current;seen.current.clear();busy.current=false;setEvents([]);setGestures(EMPTY_SIGNALS);setPeople(null);setFocusedPerson(null);setRoleVisible(false);setFollowed(null);setTime(0);setSelected(null);setPrompt(null);setAnswer(null);setAnswerOpen(false);setAsking(false);setTranscript('');setDock(null);setMinimized(false);setSeeking(false);setPlaying(false);pendingSeek.current=null;speechContext.current=null;personPoint.current=null;selection.current={candidate:null,since:0,blank:0};selector.current.reset();
  void api<EventItem[]>(`/videos/${clipId}/events`).then(e=>{if(epoch.current===generation)setEvents(e);}).catch(e=>{if(epoch.current===generation)setError(e.message);});
  void api<GestureData>(`/videos/${clipId}/gestures`).then(g=>{if(epoch.current===generation)setGestures(g);}).catch(e=>{if(epoch.current===generation)setError(e.message);});
 },[clipId]);
 useEffect(()=>{
  if(!assistanceEnabled||!playing||seeking||!currentEvent||seen.current.has(currentEvent.event_id))return;
  seen.current.add(currentEvent.event_id);setSelected(currentEvent.event_id);setPrompt(currentEvent.event_id);setRuleId(linkedRule(currentEvent));
  if(mode==='instant_full'){setDock('rule');setMinimized(false);}
  log('event_prompt',{event_id:currentEvent.event_id,mode});
 },[assistanceEnabled,playing,seeking,currentEvent,mode,log]);
 useEffect(()=>{if(!prompt||mode==='instant_full')return;const timer=setTimeout(()=>setPrompt(null),5500);return()=>clearTimeout(timer);},[prompt,mode]);
 const pause=useCallback(()=>{video.current?.pause();},[]);
 const closeDock=useCallback(()=>{setDock(null);setMinimized(false);log('close_explanation');},[log]);
 useEffect(()=>{const close=(e:KeyboardEvent)=>{if(e.key==='Escape'){closeDock();setLibraryOpen(false);setHelpOpen(false);setEyeOpen(false);}};window.addEventListener('keydown',close);return()=>window.removeEventListener('keydown',close);},[closeDock]);
 const openDock=useCallback((next:Dock,explicit=true)=>{
  if(explicit&&latest.current.autoPause)pause();if(next==='rule')setRuleId(linkedRule(latest.current.event));setDock(next);setMinimized(false);setEyeOpen(false);setLibraryOpen(false);setHelpOpen(false);log('open_'+next,{explicit});
 },[pause,log]);
 const gazeDwell=useCallback(()=>{if(latest.current.event){openDock('rule');log('gaze_expand',{event_id:latest.current.event.event_id});}},[openDock,log]);
 const updatePersonPoint=useCallback((point:{area:string;videoX:number|null;videoY:number|null;errorPx:number|null}|null)=>{
  const state=latest.current;
  if(state.followed||state.dock)return;
  if(!state.gazeOptions.highlight||!point||point.area!=='Court'||point.videoX===null||point.videoY===null||!state.gaze.face||!state.gaze.calibrated||point.errorPx===null||point.errorPx>personPrecisionLimit()){
   selector.current.reset();setFocusedPerson(null);setRoleVisible(false);setFocusStatus(state.gaze.calibrated?'Look at a person':'Calibration required');return;
  }
  if(!state.people||!video.current)return;
  const t=video.current.currentTime,rect=videoRect(video.current),match=matchPerson(state.people,t,{videoX:point.videoX,videoY:point.videoY,errorPx:point.errorPx,displayWidth:rect.width,displayHeight:rect.height},selector.current.current,state.gazeOptions.matching==='point');
  const id=selector.current.update(match,performance.now()),person=personAt(state.people,t,id);
  if(person?.person_id!==state.focusedPerson?.person_id){setFocusedPerson(person);setRoleVisible(false);log(person?'gaze_person_select':'gaze_person_clear',{person_id:id,score:match.score,margin:match.margin,reason:match.reason,candidates:match.candidates,matching:state.gazeOptions.matching,error_px:point.errorPx,shot:person?.shot});}
  setFocusStatus(match.reason==='ambiguous'?'Overlapping people · hold your gaze':person?'Person selected':match.reason==='empty'?'Empty court':'Waiting for a video frame');
 },[log]);
 const updateGazeOptions=useCallback((options:{highlight:boolean;labels:boolean;guidance:boolean;matching:'probabilistic'|'point'})=>{setGazeOptions(options);if(!options.highlight){selector.current.reset();setFocusedPerson(null);setFollowed(null);}},[]);
 useEffect(()=>{
  if(!focusedPerson)return;
  const timer=setTimeout(()=>setRoleVisible(true),1000);
  return()=>clearTimeout(timer);
 },[focusedPerson?.person_id]);
 function seek(value:number){
  setFocusedPerson(null);setFollowed(null);personPoint.current=null;selection.current={candidate:null,since:0,blank:0};selector.current.reset();
  const bounded=Math.max(0,Math.min(clip?.duration||value,value));if(!video.current)return;
  if(video.current.readyState===0)pendingSeek.current=bounded;else video.current.currentTime=bounded;
  setTime(bounded);setSeeking(true);const past=[...events].reverse().find(e=>e.start_time<=bounded);setSelected(past?.event_id||null);setRuleId(linkedRule(past));setPrompt(null);seen.current=new Set(events.filter(e=>e.start_time<bounded-1).map(e=>e.event_id));log('seek',{event_id:past?.event_id},bounded);
 }
 function selectEvent(e:EventItem){pause();seek(e.start_time);setSelected(e.event_id);setRuleId(linkedRule(e));seen.current.add(e.event_id);setPrompt(e.event_id);openDock('info');log('select_event',{event_id:e.event_id},e.start_time);}
 function switchClip(id:string){pause();setClipId(id);setLibraryOpen(false);log('switch_clip',{to:id});}
 function changeMode(next:Mode){setMode(next);if(next==='timing_aware')closeDock();else if(event)openDock(event.gesture_type==='foul_signal'?'signal':'rule',false);log('mode_change',{mode:next});}
 const onSpeechActive=useCallback((active:boolean)=>{
  const element=video.current;
  if(active){const state=latest.current,t=element?.currentTime??state.time,person=personAt(state.people,t,state.followed||state.focusedPerson?.person_id||null),related=linkedEvent(state.events,person,t);speechContext.current=snapshot(state.clipId,t,person,related?.event_id||recentEvent(state.events,t)?.event_id||null,state.dock?'inspecting':state.followed?'following':'natural');log('speech_context',speechContext.current,t);if(element&&originalVolume.current===null){originalVolume.current=element.volume;try{element.volume=Math.min(.12,element.volume);}catch{/* Some Safari devices do not support programmatic volume. */}}}
  else if(element&&originalVolume.current!==null){try{element.volume=originalVolume.current;}catch{/* Volume control is optional. */}originalVolume.current=null;}
 },[log]);
 const ask=useCallback(async(question:VoiceQuestion,display:string,recognized:string)=>{
  if(busy.current)return;
  const state=latest.current,t=video.current?.currentTime??state.time,p=personAt(state.people,t,state.followed||state.focusedPerson?.person_id||null);
  const context=speechContext.current?.clipId===state.clipId?speechContext.current:snapshot(state.clipId,t,p,linkedEvent(state.events,p,t)?.event_id||recentEvent(state.events,t)?.event_id||null,state.dock?'inspecting':state.followed?'following':'natural');speechContext.current=null;
  const questionEvent=state.events.find(e=>e.event_id===context.eventId)||null;
  const focused=context.person,focusedEvent=linkedEvent(state.events,focused,context.time),focusedEventId=focusedEvent?.event_id;
  if(['who_focused','doing_focused','follow','unfollow','replay_focused'].includes(question)) {
   let text='';
   if(question==='who_focused')text=focused?(focused.role?`The outlined person is a ${focused.role.toLowerCase()}. The name and team are not established from this clip.`:`A person is outlined in shot ${focused.shot}. The name, team and role are not established.`):'No person is reliably selected. Recalibrate, then keep your gaze on one person.';
   if(question==='doing_focused')text=focused?(focusedEvent?focusedEvent.description:'This is a visible tracked person. This clip does not establish a reliable action or rule relation for them.'):'No person is reliably selected. Recalibrate, then keep your gaze on one person.';
   if(question==='follow'){if(focused&&personAt(state.people,video.current?.currentTime??state.time,focused.person_id)){setFollowed(focused.person_id);text=`Following shot ${focused.shot} person ${focused.person_id.split('-')[1]} until you stop or the shot ends.`;}else text='The selected person is no longer visible in this shot. Look at the person again before following.';}
   if(question==='unfollow'){setFollowed(null);text='Natural gaze selection is active again.';}
   if(question==='replay_focused'){if(focusedEvent){selectEvent(focusedEvent);const replayPerson=personAt(state.people,focusedEvent.start_time,focused?.person_id||null);if(replayPerson){setFocusedPerson(replayPerson);setFollowed(replayPerson.person_id);}text='Replaying the observed event linked to this person.';}else text='No event is reliably linked to the outlined person, so replay was not changed.';}
   setAnswerOpen(true);setAsking(false);setCorrecting(false);setTranscript(recognized);setAnswer({event_id:focusedEventId||null,intent:question,text,needs_event_selection:false,candidates:[],sources:[],suggestions:[]});log('focused_question',{question,person_id:focused?.person_id||null,linked_event:focusedEventId||null},context.time);
   return;
  }
  if(question==='replay_focused'&&focusedEvent){/* Handled above. */}
  if(question==='recap'){
   const last=recentEvent(state.events,context.time);setAnswer({event_id:last?.event_id||null,intent:'recap',text:last?`${last.title}. ${last.description} ${last.facts.penalty||'The exact restart is not established by this clip.'}`:'No preceding event is established in this clip yet.',needs_event_selection:false,candidates:[],sources:[],suggestions:[]});setAnswerOpen(true);setTranscript(recognized);log('recap',{event_id:last?.event_id},context.time);return;
  }
  if(question==='signal'&&focused&&!focusedEvent){setAnswer({event_id:null,intent:'signal',text:'No verified referee signal is linked to the person selected when you started speaking.',needs_event_selection:false,candidates:[],sources:[],suggestions:[]});setAnswerOpen(true);setTranscript(recognized);return;}
  if(questionEvent){setSelected(questionEvent.event_id);setRuleId(linkedRule(questionEvent));}

  const generation=epoch.current;lastQuestionContext.current=context;busy.current=true;setCorrecting(false);setAsking(true);setAnswerOpen(true);setTranscript(recognized);log('fixed_question',{question,transcript:recognized},context.time);
  if(question==='signal')openDock('signal');
  if(question==='rule'){setRuleId(questionEvent?.rule_id||'unknown');openDock('rule');}
  try{
   const result=await api<Answer>(`/ask?video_id=${state.clipId}&session_id=${session.current}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:display,current_event_id:context.eventId,asked_at_video_time:context.time,mode:state.mode,conversation:[],focus_context:context})});
   if(epoch.current===generation)setAnswer(result);
  }catch(e){if(epoch.current===generation)setError((e as Error).message);}
  finally{if(epoch.current===generation){setAsking(false);busy.current=false;}}
 },[log,openDock]);
 function correctQuestion(id:string){const q=QUESTIONS.find(q=>q.id===id);if(!q)return;speechContext.current=lastQuestionContext.current;log('correct_question',{question:id});void ask(q.id,q.display,q.display);}
 function enableSensors(){setEyeActive(true);setVoiceActive(true);setEyeOpen(true);setDock(null);setHelpOpen(false);setLibraryOpen(false);log('enable_sensors');}
 function disableGuide(){setAssistanceEnabled(false);setEyeActive(false);setVoiceActive(false);setEyeOpen(false);setHelpOpen(false);setLibraryOpen(false);setDock(null);setAnswerOpen(false);setPrompt(null);setFocusedPerson(null);setFollowed(null);personPoint.current=null;log('disable_assistance');}
 useEffect(()=>{if(!eyeActive){setFocusedPerson(null);personPoint.current=null;}},[eyeActive]);
 useEffect(()=>{
  const element=video.current;if(!element)return;let id=0,stopped=false;
  const tick=()=>{if(stopped)return;const t=element.currentTime;setTime(t);const f=latest.current.people?.frames;
   const state=latest.current,activeId=state.followed||state.focusedPerson?.person_id||null,current=personAt(state.people,t,activeId),frame=state.people?nearestFrame(state.people,t):null;
   if(activeId&&!current){if(!missing.current)missing.current=performance.now();if(performance.now()-missing.current>900){setFollowed(null);setFocusedPerson(null);selector.current.reset();setFocusStatus('Person lost · look again');log('focus_lost',{person_id:activeId});}}else missing.current=0;
   if(state.followed&&current&&current.person_id===state.followed)setFocusedPerson(old=>old?.person_id===current.person_id&&old.quality===current.quality?old:current);
   if(frame&&state.focusedPerson&&frame.shot!==state.focusedPerson.shot){selector.current.reset();}
   if(f&&latest.current.focusedPerson){let lo=0,hi=f.length-1,ix=-1;while(lo<=hi){const m=(lo+hi)>>1;if(f[m].time<=t){ix=m;lo=m+1;}else hi=m-1;}if(ix<0||f[ix].shot!==latest.current.focusedPerson.shot){setFocusedPerson(null);setFollowed(null);selection.current={candidate:null,since:0,blank:0};}}
   id=element.requestVideoFrameCallback?element.requestVideoFrameCallback(tick):requestAnimationFrame(tick);};tick();
  return()=>{stopped=true;if(element.cancelVideoFrameCallback)element.cancelVideoFrameCallback(id);else cancelAnimationFrame(id);};
 },[clipId,log]);
 const clipIndex=clips.findIndex(c=>c.video_id===clipId);
 const previewSignal=nearestSignal&&Math.abs((nearestSignal.frame_time??nearestSignal.start_time)-(event?.start_time??time))<18?nearestSignal:null;
 return <main className="app-shell"><div className="media-stage" ref={stage}>
  {clip&&<video key={clipId} ref={video} poster={clip.poster} playsInline preload="metadata" aria-label="Basketball replay" muted={muted} onClick={playPause}
   onLoadedMetadata={e=>{e.currentTarget.playbackRate=rate;if(pendingSeek.current!==null){e.currentTarget.currentTime=pendingSeek.current;pendingSeek.current=null;}}}
   onTimeUpdate={e=>setTime(e.currentTarget.currentTime)} onSeeking={()=>setSeeking(true)} onSeeked={e=>{setSeeking(false);setTime(e.currentTarget.currentTime);}}
   onPlay={()=>setPlaying(true)} onPause={()=>setPlaying(false)} onEnded={()=>setPlaying(false)} onError={onMediaError}/>}
  {!clip&&<div className="loading-stage">Loading replays…</div>}
  {!assistanceEnabled&&<button className="assist-entry" data-aoi="Enable assistance" onClick={()=>{setAssistanceEnabled(true);log('enable_assistance');}}><Activity size={15}/>Court guide</button>}
  {assistanceEnabled&&people&&!seeking&&<PersonOverlay data={people} time={time} video={video} personId={followed||focusedPerson?.person_id||null} showLabel={gazeOptions.labels&&roleVisible&&(!followed||focusedPerson?.person_id===followed)} locked={!!followed}/>}
  {assistanceEnabled&&!seeking&&<RefereeOverlay key={"outline-"+clipId} data={gestures} time={time} video={video} enabled={outline}/>}
  {assistanceEnabled&&<header className="toolbar" data-aoi="Controls"><div className="brand"><span className="brand-ball"/><div><h1>CourtSense</h1><span>Basketball replay</span></div></div>
   <div className="clip-controls"><button className="icon-button" title="Previous clip" disabled={clipIndex<=0} onClick={()=>switchClip(clips[clipIndex-1].video_id)}><ChevronLeft size={16}/></button><button className="library-button" aria-expanded={libraryOpen} onClick={()=>{setLibraryOpen(!libraryOpen);setEyeOpen(false);setHelpOpen(false);}}><Film size={14}/>{clip?.title||'Replays'}<span>/{clips.length}</span><ChevronDown size={12}/></button><button className="icon-button" title="Next clip" disabled={clipIndex<0||clipIndex===clips.length-1} onClick={()=>switchClip(clips[clipIndex+1].video_id)}><ChevronRight size={16}/></button></div>
   <div className="toolbar-right"><button className="text-button" title="Return to video only" onClick={disableGuide}><X size={14}/>Video only</button><div className="mode-control" aria-label="Explanation timing"><button aria-pressed={mode==='timing_aware'} onClick={()=>changeMode('timing_aware')}>On demand</button><button aria-pressed={mode==='instant_full'} onClick={()=>changeMode('instant_full')}>Instant</button></div>
    <button className={'icon-button '+(outline?'is-on':'')} title={outline?'Hide arm outlines':'Show arm outlines'} aria-pressed={outline} onClick={()=>setOutline(!outline)}><ScanLine size={16}/></button>
    <button className="icon-button" title="Rule examples" onClick={()=>openDock('rule')}><BookOpen size={16}/></button>
    <button className={'icon-button '+(voiceActive?'is-on':'')} title={voiceActive?'Stop listening':'Start listening'} aria-pressed={voiceActive} onClick={()=>setVoiceActive(!voiceActive)}>{voiceActive?<Mic size={16}/>:<MicOff size={16}/>}</button>
    <button className={'icon-button '+(eyeActive?'is-on':'')} title="Eye tracking settings" aria-expanded={eyeOpen} onClick={()=>{setEyeOpen(!eyeOpen);setDock(null);setHelpOpen(false);setLibraryOpen(false);}}><Eye size={16}/></button>
    {!eyeActive&&!voiceActive&&<button className="sensor-button" onClick={enableSensors}>Enable sensors</button>}
    <button className="icon-button" title="Voice questions" aria-expanded={helpOpen} onClick={()=>{setHelpOpen(!helpOpen);setEyeOpen(false);setLibraryOpen(false);}}><HelpCircle size={16}/></button>
   </div>
  </header>}
  {assistanceEnabled&&libraryOpen&&<section className="library-popover" data-aoi="Replay library" aria-label="Replay library"><header><strong>{clips.length} replays</strong><button className="icon-button" title="Close replay library" onClick={()=>setLibraryOpen(false)}><X size={14}/></button></header><div className="clip-grid">{clips.map((c,i)=><button key={c.video_id} className={clipId===c.video_id?'selected':''} onClick={()=>switchClip(c.video_id)} disabled={!c.available}><img src={c.poster} alt=""/><span><strong>{String(i+1).padStart(2,'0')}</strong>{fmt(c.duration)}</span><small>{c.teams?.map(t=>t.short).join(' · ')||c.title}</small></button>)}</div></section>}
  {assistanceEnabled&&helpOpen&&<section className="questions-popover" data-aoi="Voice help" aria-label="Voice questions"><header><strong><Mic size={14}/>Hands-free questions</strong><button className="icon-button" title="Close voice questions" onClick={()=>setHelpOpen(false)}><X size={14}/></button></header><p>Enable the microphone once, then ask:</p><ul>{QUESTIONS.map(q=><li key={q.id}>{q.display}</li>)}</ul><label className="setting-row"><span>Pause when inspecting</span><input type="checkbox" checked={autoPause} onChange={e=>setAutoPause(e.target.checked)}/></label></section>}
  <EyeTracking active={eyeActive} open={eyeOpen} onClose={()=>setEyeOpen(false)} onToggle={()=>setEyeActive(!eyeActive)} video={video} clipId={clipId} onState={setGaze} onPoint={updatePersonPoint} onDwell={gazeDwell} onCalibrate={pause} onOptions={updateGazeOptions}/>
  {assistanceEnabled&&prompt&&callPrompt&&<button className="call-prompt" data-aoi="Call prompt" onClick={()=>{setSelected(callPrompt.event_id);setRuleId(linkedRule(callPrompt));openDock(callPrompt.gesture_type==='foul_signal'?'signal':'rule');}}><span className="call-dot"/><span><strong>{callPrompt.title}</strong><small>{fmt(callPrompt.start_time)} · Tap to inspect</small></span><ChevronRight size={16}/><span className="dismiss-prompt" role="button" aria-label="Dismiss call prompt" tabIndex={0} onClick={e=>{e.stopPropagation();setPrompt(null);}} onKeyDown={e=>{if(e.key==='Enter'){e.stopPropagation();setPrompt(null);}}}><X size={12}/></span></button>}
  {assistanceEnabled&&(focusedPerson||followed)&&<div className="focus-controls" data-aoi="Focus controls"><span>{followed?'Following person':focusedPerson?.role||'Person selected'}</span><button className="text-button" onClick={()=>setFollowed(followed?null:focusedPerson?.person_id||null)}>{followed?'Release follow':'Follow person'}</button></div>}
  {assistanceEnabled&&eyeActive&&gaze.calibrated&&!focusedPerson&&!followed&&<div className="focus-status" aria-live="polite">{focusStatus}</div>}
  {assistanceEnabled&&gazeOptions.guidance&&currentEvent&&!dock&&<div className="viewing-guidance" data-aoi="Viewing guidance">{currentEvent.facts.resume_time&&time>=currentEvent.facts.resume_time-2?'Watch the restart location':'Watch the referee · ask “Show the referee signal”'}</div>}
  {assistanceEnabled&&currentSignal&&!dock&&!seeking&&<button className="signal-peek" data-aoi="Signal prompt" onClick={()=>openDock('signal')}><Activity size={13}/>{event&&linkedRule(event)!=='unknown'?`${event.title} · rule ready`:currentSignal.label}<ChevronRight size={12}/></button>}
  {assistanceEnabled&&dock&&<aside className={'inspection-dock '+(minimized?'minimized':'')+(!playing?' paused':'')} data-aoi="Explanation" aria-label="Replay inspection"><header><strong>{dock==='rule'?'Rule example':dock==='signal'?'Referee signal':'Call details'}</strong><div><button className="icon-button" title={minimized?'Expand explanation':'Minimize explanation'} onClick={()=>setMinimized(!minimized)}>{minimized?<Maximize size={13}/>:<Minus size={14}/>}</button><button className="icon-button" title="Close explanation" onClick={closeDock}><X size={15}/></button></div></header>
   {!minimized&&<><div className="inspection-tabs"><button aria-pressed={dock==='rule'} onClick={()=>setDock('rule')}><BookOpen size={12}/>Rule</button><button aria-pressed={dock==='signal'} onClick={()=>setDock('signal')}><ScanLine size={12}/>Signal</button><button aria-pressed={dock==='info'} onClick={()=>setDock('info')}><Info size={12}/>Details</button></div>
    <div className="inspection-content">
     {dock==='rule'&&<>{event&&<div className="event-rule-link"><div><strong>{event.title}</strong><span>{event.facts.rule_confidence?'Visual interpretation':event.facts.rule_evidence?'Reviewed referee action':'Exact call not confirmed'}</span></div><small>{event.facts.rule_evidence||event.description}</small></div>}{previewSignal&&<button className="comparison-strip" onClick={()=>setDock('signal')}><img src={outline&&previewSignal.outlined_image?previewSignal.outlined_image:previewSignal.image} alt="Observed official signal"/><span><strong>{previewSignal.label}</strong><small>{fmt(previewSignal.frame_time??previewSignal.start_time)} · Enlarge signal</small></span><ChevronRight size={13}/></button>}<RuleScene rules={rules} initial={ruleId} onRuleChange={setRuleId}/></>}
     {dock==='signal'&&(previewSignal?<section className="signal-detail"><div className="gesture-model"><GestureAnimation signalType={previewSignal.signal_type||previewSignal.gesture||'report'}/><span>Modelled signal</span></div><div className="hand-evidence"><img className="signal-image" src={outline&&previewSignal.outlined_image?previewSignal.outlined_image:previewSignal.image} alt="Observed referee with arm context"/>{previewSignal.hand_pose?.status==='ok'&&previewSignal.hand_pose?.image?(<><img className="hand-image" src={previewSignal.hand_pose.image} alt="Real hand crop with finger landmarks"/><div className="hand-status">{previewSignal.hand_pose.status==='ok'?`${previewSignal.hand_pose.landmark_count} landmarks · matched to referee wrist · ${fmt(previewSignal.hand_pose.frame_time??previewSignal.frame_time??previewSignal.start_time)}`:'Hand is too small or obscured for finger landmarks.'}</div></>):(<><div className="hand-status">Referee context shown. Finger detail is displayed only when matched to this official’s wrist.</div></>)}</div><h2>{previewSignal.label}</h2><p>{previewSignal.description||'Visible official action in the replay.'}</p><div className="signal-meta"><span>{fmt(previewSignal.frame_time??previewSignal.start_time)}</span>{previewSignal.source_width&&<span>Source {previewSignal.source_width} × {previewSignal.source_height} px</span>}</div><label className="setting-row"><span>Arm outline</span><input type="checkbox" checked={outline} onChange={e=>setOutline(e.target.checked)}/></label><button className="text-button" onClick={()=>{pause();seek(previewSignal.frame_time??previewSignal.start_time);}}><RotateCcw size={13}/>View exact frame</button><button className="text-button" onClick={()=>setDock('rule')}><BookOpen size={13}/>Compare with a rule example</button></section>:<div className="empty-pane"><ScanLine size={24}/><p>No clear referee signal is available for this moment.</p><small>Ordinary poses and obscured hands are omitted.</small></div>)}
     {dock==='info'&&(event?<section className="event-detail"><span className="source-badge">{event.record_url?'Match record':event.source==='broadcast_commentary'?'Broadcast commentary':'Clip observation'}</span><h2>{event.title}</h2><p>{event.description}</p><dl><div><dt>Video time</dt><dd>{fmt(event.start_time)}</dd></div><div><dt>Player</dt><dd>{event.facts.player||'Not established'}</dd></div><div><dt>Team</dt><dd>{event.facts.team||'Not established'}</dd></div><div><dt>Free throws</dt><dd>{event.facts.free_throws??'Not established'}</dd></div><div><dt>Possession</dt><dd>{event.facts.next_possession||'Check the restart'}</dd></div></dl><p className="penalty-note">{event.facts.penalty||event.explanation.consequence||'Exact penalty is not established in the available clip.'}</p><button className="text-button" onClick={()=>{void ask('why_foul','Why was that a foul?','Why was that a foul?');}}>Explain this call</button><button className="text-button" disabled={reported===event.event_id} onClick={()=>{log('recognition_feedback',{event_id:event.event_id,issue:'incorrect_recognition'});setReported(event.event_id);}}>{reported===event.event_id?'Feedback recorded':'Report incorrect recognition'}</button>{event.record_url&&<a className="text-button" href={event.record_url} target="_blank" rel="noreferrer">Match record ↗</a>}</section>:<div className="empty-pane"><Info size={24}/><p>Select a call marker to inspect its details.</p></div>)}
    </div></>}
  </aside>}
  {answerOpen&&<section className="answer-toast" data-aoi="Answer" aria-label="Question answer" aria-live="polite"><header><small>{asking?'Preparing explanation…':transcript||'Answer'}</small><button className="icon-button" title="Close answer" onClick={()=>setAnswerOpen(false)}><X size={13}/></button></header>{answer&&!asking&&<><p>{answer.text}</p><button className="rule-detail-toggle" onClick={()=>setCorrecting(!correcting)}>Correct question</button>{correcting&&<select className="correction-select" aria-label="Correct recognized question" defaultValue="" onChange={e=>correctQuestion(e.target.value)}><option value="" disabled>Choose the intended question</option>{QUESTIONS.map(q=><option key={q.id} value={q.id}>{q.display}</option>)}</select>}</>}{answer?.needs_event_selection&&answer.candidates.map(c=><button className="text-button" key={c.event_id} onClick={()=>{selectEvent(c);setAnswerOpen(false);}}>{fmt(c.start_time)} {c.title}</button>)}</section>}
  {error&&<div className="error-toast" role="alert">{error}<button className="icon-button" title="Dismiss error" onClick={()=>setError('')}><X size={13}/></button></div>}
  {assistanceEnabled&&<footer className="transport" data-aoi="Controls"><div className="timeline"><input type="range" min={0} max={clip?.duration||1} step={.05} value={time} aria-label="Replay position" onChange={e=>seek(Number(e.target.value))}/><div className="event-markers">{events.map(e=><button title={`${fmt(e.start_time)} ${e.title}`} key={e.event_id} style={{left:(e.start_time/(clip?.duration||1))*100+'%'}} onClick={()=>selectEvent(e)}/>)}</div></div>
   <div className="transport-row"><button className="icon-button play-button" title={playing?'Pause replay':'Play replay'} onClick={playPause}>{playing?<Pause size={19}/>:<Play size={19}/>}</button><button className="icon-button" title="Back five seconds" onClick={()=>seek(time-5)}><RotateCcw size={15}/></button><span className="time-readout">{fmt(time)}<span> / {fmt(clip?.duration||0)}</span></span>{seeking&&<small className="seeking-label">Seeking…</small>}<div className="transport-space"/><VoiceControl key={clipId} active={voiceActive} onStatus={setVoiceStatus} onMatch={ask} onSpeechActive={onSpeechActive}/>{eyeActive&&<button className={'gaze-status '+(gaze.calibrated?'good':'')} title="Open eye tracking settings" onClick={()=>{setEyeOpen(true);setDock(null);}}><Eye size={12}/>{gaze.message}</button>}<span className="voice-status" title={voiceStatus}>{voiceStatus==='Microphone off'?'':/failed|denied|unavailable|not recognized|busy|Try again/.test(voiceStatus)?voiceStatus:''}</span><select className="speed-control" aria-label="Playback speed" value={rate} onChange={e=>{const n=Number(e.target.value);setRate(n);if(video.current)video.current.playbackRate=n;}}>{[.5,1,1.5,2].map(n=><option key={n} value={n}>{n}×</option>)}</select><button className="icon-button" title={muted?'Unmute replay':'Mute replay'} onClick={()=>setMuted(!muted)}>{muted?<VolumeX size={16}/>:<Volume2 size={16}/>}</button><button className="icon-button" title="Full screen" onClick={()=>void fullScreen(stage.current,video.current,setError)}><Maximize size={16}/></button></div>
  </footer>}
  {!assistanceEnabled&&<footer className="plain-transport" data-aoi="Player controls"><button className="icon-button play-button" title={playing?'Pause replay':'Play replay'} onClick={playPause}>{playing?<Pause size={20}/>:<Play size={20}/>}</button><input className="plain-timeline" type="range" min={0} max={clip?.duration||1} step={.05} value={time} aria-label="Replay position" onChange={e=>seek(Number(e.target.value))}/><span className="time-readout">{fmt(time)}<span> / {fmt(clip?.duration||0)}</span></span><button className="icon-button" title={muted?'Unmute replay':'Mute replay'} onClick={()=>setMuted(!muted)}>{muted?<VolumeX size={16}/>:<Volume2 size={16}/>}</button><button className="icon-button" title="Full screen" onClick={()=>void fullScreen(stage.current,video.current,setError)}><Maximize size={16}/></button></footer>}
 </div></main>;
}
