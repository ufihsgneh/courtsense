import {useEffect,useRef,useState} from 'react';
import type {PersonData,PersonFrame} from './types';
type Manifest=PersonData&{chunk_seconds:number;chunks:number[]};
export function usePeople(clipId:string,time:number){
 const [data,setData]=useState<PersonData|null>(null),[manifest,setManifest]=useState<Manifest|null>(null),cache=useRef(new Map<number,PersonFrame[]>()),generation=useRef(0);
 useEffect(()=>{const token=++generation.current,abort=new AbortController();setData(null);setManifest(null);cache.current.clear();if(!clipId)return;
  void fetch(`/api/videos/${clipId}/people/manifest`,{signal:abort.signal}).then(async r=>{if(!r.ok)throw Error('legacy');return r.json();}).then(m=>{if(token===generation.current)setManifest(m);}).catch(()=>{if(abort.signal.aborted)return;void fetch(`/api/videos/${clipId}/people`,{signal:abort.signal}).then(r=>r.json()).then(p=>{if(token===generation.current)setData(p);}).catch(()=>{});});return()=>abort.abort();
 },[clipId]);
 const part=Math.floor(time/(manifest?.chunk_seconds||5));
 useEffect(()=>{if(!manifest)return;const token=generation.current,abort=new AbortController();const wanted=[part,part+1,part-1].filter(i=>manifest.chunks.includes(i));
  const publish=()=>{if(token!==generation.current)return;setData({...manifest,frames:[...cache.current.entries()].filter(([i])=>Math.abs(i-part)<=1).sort((a,b)=>a[0]-b[0]).flatMap(([,f])=>f)});};
  publish();
  void (async()=>{for(const i of wanted){if(cache.current.has(i))continue;try{const r=await fetch(`/api/videos/${clipId}/people/chunks/${i}`,{signal:abort.signal});if(!r.ok)continue;const block=await r.json();if(token!==generation.current)return;cache.current.set(i,block.frames);publish();}catch{if(abort.signal.aborted)return;}}for(const i of cache.current.keys())if(Math.abs(i-part)>1)cache.current.delete(i);})();
  return()=>abort.abort();
 },[clipId,manifest,part]);return data;
}
