import {useEffect,useRef} from 'react';
import type {RefObject} from 'react';
import {ViewingClock} from './viewingMetrics';
import type {Identity,ViewInterval,ViewSnapshot} from './viewingMetrics';
const PREFIX='courtsense-viewing-outbox-v1:';
function warn(){console.warn('CourtSense viewing metrics could not persist locally. Unsent samples remain in memory until this page closes.');}
export function viewerIdentity():Identity{
 let user_id:string=crypto.randomUUID(),participant_id='';
 try{user_id=localStorage.getItem('courtsense-viewer-id')||user_id;localStorage.setItem('courtsense-viewer-id',user_id);
  const code=new URLSearchParams(location.search).get('participant');
  if(code!==null&&/^[A-Za-z0-9_-]{1,64}$/.test(code)){localStorage.setItem('courtsense-participant',code);}
  participant_id=localStorage.getItem('courtsense-participant')||'';
 }catch{warn();}
 return {user_id,participant_id,session_id:crypto.randomUUID()};
}
export function useViewingMetrics(video:RefObject<HTMLVideoElement>,videoId:string,guide:boolean,explanationMode:'timing_aware'|'instant_full',identity:Identity){
 const state=useRef({videoId,guide,explanationMode});
 const clock=useRef<ViewingClock|null>(null),buffer=useRef<ViewInterval[]>([]),sending=useRef(false);
 const initialized=useRef(false);
 const persist=()=>{while(buffer.current.length){const item=buffer.current[0];try{localStorage.setItem(PREFIX+item.interval_id,JSON.stringify(item));buffer.current.shift();}catch{warn();break;}}};
 const pending=()=>{const rows:ViewInterval[]=[];try{for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(k?.startsWith(PREFIX)){try{rows.push(JSON.parse(localStorage.getItem(k)||'null'));}catch{/* Leave invalid data for inspection. */}}}}catch{/* Storage unavailable. */}return rows.filter(Boolean).sort((a,b)=>a.client_start.localeCompare(b.client_start)).slice(0,30);};
 const drain=async()=>{
  if(sending.current)return;sending.current=true;
  try{
   persist();const items=pending(),batch=items.length?items:buffer.current.slice(0,30);if(!batch.length)return;
   const response=await fetch('/api/analytics/viewing/intervals',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({intervals:batch}),keepalive:true});
   if(response.ok){const ack=await response.json();const ids=new Set<string>(ack.acknowledged);for(const id of ids){try{localStorage.removeItem(PREFIX+id);}catch{/* memory-only mode */}}buffer.current=buffer.current.filter(x=>!ids.has(x.interval_id));}
  }catch{/* Retry immutable intervals at next heartbeat, online event or visit. */}finally{sending.current=false;}
 };
 const waiting=useRef(false);
 const read=():ViewSnapshot=>{const v=video.current,s=state.current;return {videoId:s.videoId,mode:s.guide?'court_guide':'plain_video',explanationMode:s.explanationMode,mediaTime:v?.currentTime||0,rate:v?.playbackRate||1,visible:document.visibilityState==='visible',playing:!!v&&!v.paused&&!v.ended,seeking:!!v?.seeking,waiting:waiting.current||!!v&&v.readyState<2};};
 const sample=(reason:string,discard=false)=>clock.current?.sample(read(),performance.now(),Date.now(),reason,discard);
 useEffect(()=>{
  if(!initialized.current){initialized.current=true;clock.current=new ViewingClock(identity,item=>buffer.current.push(item));}
  sample('mount');
  const timer=setInterval(()=>{sample('heartbeat');persist();},1000),upload=setInterval(()=>void drain(),10000);
  const hide=()=>{sample('visibility');void drain();};
  const pagehide=()=>{sample('pagehide');persist();try{const items=pending();if(items.length)navigator.sendBeacon('/api/analytics/viewing/intervals',new Blob([JSON.stringify({intervals:items})],{type:'application/json'}));}catch{ /* Persisted queue will retry. */ }};
  const online=()=>void drain();document.addEventListener('visibilitychange',hide);window.addEventListener('pagehide',pagehide);window.addEventListener('online',online);void drain();
  return()=>{sample('unmount');persist();clearInterval(timer);clearInterval(upload);document.removeEventListener('visibilitychange',hide);window.removeEventListener('pagehide',pagehide);window.removeEventListener('online',online);void drain();};
 },[]);
 useEffect(()=>{sample('mode_change');state.current={videoId:state.current.videoId,guide,explanationMode};sample('mode_change');persist();void drain();},[guide,explanationMode]);
 useEffect(()=>{
  sample('clip_change',true);state.current={...state.current,videoId};waiting.current=false;sample('clip_change',true);
  const v=video.current;if(!v)return;
  const playing=()=>{sample('playing');waiting.current=false;sample('playing');};
  const wait=()=>{sample('buffering');waiting.current=true;sample('buffering');};
  const seeking=()=>sample('seeking',true);
  const boundary=(e:Event)=>{sample(e.type,e.type==='seeked');persist();void drain();};
  v.addEventListener('playing',playing);v.addEventListener('waiting',wait);v.addEventListener('seeking',seeking);
  const events=['pause','ended','seeked','ratechange','error'];events.forEach(e=>v.addEventListener(e,boundary));
  return()=>{sample('clip_leave',true);persist();void drain();v.removeEventListener('playing',playing);v.removeEventListener('waiting',wait);v.removeEventListener('seeking',seeking);events.forEach(e=>v.removeEventListener(e,boundary));};
 },[videoId]);
}
