import {useCallback,useEffect,useRef,useState} from 'react';
import type {Clip} from './types';
type Instance={loadSource:(s:string)=>void;attachMedia:(v:HTMLMediaElement)=>void;on:(s:string,f:(e:string,d:{fatal?:boolean})=>void)=>void;destroy:()=>void};
type Constructor={Events:{ERROR:string};isSupported:()=>boolean;new(config:object):Instance};
declare global{interface Window{Hls?:Constructor}}
let loader:Promise<Constructor>|null=null;
function library(){if(window.Hls)return Promise.resolve(window.Hls);return loader??=new Promise((resolve,reject)=>{const script=document.createElement('script');script.src='/vendor/hls.light.min.js';script.onload=()=>window.Hls?resolve(window.Hls):reject(Error('Playback library unavailable'));script.onerror=()=>{loader=null;reject(Error('Playback library unavailable'));};document.head.append(script);});}
export function usePlayback(video:React.RefObject<HTMLVideoElement>,clip:Clip|undefined,onError:(s:string)=>void){
 const fallback=useRef<()=>void>(()=>{}),intent=useRef(false),[format,setFormat]=useState('');
 useEffect(()=>{
  const v=video.current;if(!v||!clip)return;let cancelled=false,hls:Instance|null=null,usedMp4=false;
  const mp4=`/media/${encodeURIComponent(clip.video_id)}.mp4`;
  intent.current=false;
  const useMp4=()=>{if(cancelled||usedMp4)return;usedMp4=true;const time=Number.isFinite(v.currentTime)?v.currentTime:0;hls?.destroy();hls=null;v.src=mp4;v.load();setFormat('MP4 compatibility playback');const restore=()=>{if(cancelled)return;if(time>0&&time<v.duration)v.currentTime=time;if(intent.current)void v.play().catch(e=>{if(!cancelled&&e.name!=='AbortError')onError('This video could not play. Reload it or choose another clip.');});};v.addEventListener('loadedmetadata',restore,{once:true});};
  fallback.current=()=>{if(usedMp4){onError('The video file could not load. Retry playback or choose another clip.');return;}useMp4();};
  const source=clip.url||mp4;
  if(source.endsWith('.m3u8')){
   if(v.canPlayType('application/vnd.apple.mpegurl')){v.src=source;setFormat('HLS playback');}
   else void library().then(Hls=>{if(cancelled)return;if(!Hls.isSupported()){useMp4();return;}hls=new Hls({maxBufferLength:8,maxMaxBufferLength:12,backBufferLength:8,maxBufferSize:12000000});hls.on(Hls.Events.ERROR,(_e,d)=>{if(d.fatal)useMp4();});hls.attachMedia(v);hls.loadSource(source);setFormat('HLS playback');}).catch(()=>useMp4());
  }else useMp4();
  return()=>{cancelled=true;hls?.destroy();fallback.current=()=>{};};
 },[clip,video,onError]);
 const playPause=useCallback(()=>{const v=video.current;if(!v)return;if(!v.paused){intent.current=false;v.pause();return;}intent.current=true;void v.play().catch((e:DOMException)=>{if(e.name==='AbortError')return;if(e.name==='NotSupportedError'){fallback.current();return;}onError(e.name==='NotAllowedError'?'Press Play again to allow playback.':'Playback could not start. Retry or choose another clip.');});},[video,onError]);
 return {playPause,onMediaError:()=>fallback.current(),format};
}
export async function fullScreen(stage:HTMLElement|null,video:HTMLVideoElement|null,onError:(s:string)=>void){
 try{if(stage?.requestFullscreen){await stage.requestFullscreen();return;}const legacy=video as HTMLVideoElement&{webkitEnterFullscreen?:()=>void};if(legacy?.webkitEnterFullscreen){legacy.webkitEnterFullscreen();return;}onError('Full screen is unavailable here. Use your browser’s full-screen command.');}catch{onError('Full screen could not open. Use your browser’s full-screen command.');}
}
