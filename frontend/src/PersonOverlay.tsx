import {useEffect,useState} from 'react';
import {videoRect} from './gaze';
import type {PersonData} from './types';

import {nearestFrame,matchPerson} from './selection';
export {nearestFrame} from './selection';
export function candidatePerson(data:PersonData,time:number,point:{videoX:number;videoY:number}){return matchPerson(data,time,point).person;}

type Props={data:PersonData;time:number;video:React.RefObject<HTMLVideoElement>;personId:string|null;showLabel:boolean;locked:boolean};

export default function PersonOverlay({data,time,video,personId,showLabel,locked}:Props) {
  const [bounds,setBounds]=useState({left:0,top:0,width:0,height:0});
  useEffect(()=>{
    const element=video.current;if(!element)return;
    const update=()=>{if(!element.isConnected||!element.parentElement)return;const rect=videoRect(element),parent=element.parentElement.getBoundingClientRect();setBounds({...rect,left:rect.left-parent.left,top:rect.top-parent.top});};
    update();element.addEventListener('loadedmetadata',update);window.addEventListener('resize',update);
    const observer=new ResizeObserver(update);observer.observe(element);
    return()=>{element.removeEventListener('loadedmetadata',update);window.removeEventListener('resize',update);observer.disconnect();};
  },[video]);
  const frame=nearestFrame(data,time);
  const person=frame?.persons.find(item=>item.person_id===personId);
  if(!person||!person.contour.length)return null;
  const [x1,y1]=person.bbox;
  return <div className="person-layer" style={bounds} aria-label="Selected person outline">
    <svg viewBox="0 0 1000 1000" preserveAspectRatio="none" aria-hidden="true">
      <polygon points={person.contour.map(([x,y])=>`${x*1000},${y*1000}`).join(' ')} className={locked?'person-outline locked':'person-outline'}/>
    </svg>
    {showLabel&&person.role&&<span className="person-role" style={{left:`${x1*100}%`,top:`${Math.max(0,y1-.085)*100}%`}}>{person.role}{locked?' · Followed':''}</span>}
  </div>;
}
