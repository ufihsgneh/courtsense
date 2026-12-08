import {useEffect,useState} from 'react';
import {videoRect} from './gaze';
import type {GestureData,Referee} from './types';
export function nearestReferees(data:GestureData,time:number):Referee[]{
 let low=0,high=data.frames.length-1,index=-1;
 while(low<=high){const mid=(low+high)>>1;if(data.frames[mid].time<=time){index=mid;low=mid+1;}else high=mid-1;}
 return index>=0&&time-data.frames[index].time<1/Math.max(1,data.fps)+.08?data.frames[index].referees.filter(r=>r.call_moment===true):[];
}
export default function RefereeOverlay({data,time,video,enabled}:{data:GestureData;time:number;video:React.RefObject<HTMLVideoElement>;enabled:boolean}){
 const [bounds,setBounds]=useState({left:0,top:0,width:0,height:0});
 useEffect(()=>{
  const element=video.current;if(!element)return;
  const update=()=>{if(!element.isConnected||!element.parentElement)return;const rect=videoRect(element),parent=element.parentElement.getBoundingClientRect();setBounds({...rect,left:rect.left-parent.left,top:rect.top-parent.top});};
  update();element.addEventListener('loadedmetadata',update);window.addEventListener('resize',update);const observer=new ResizeObserver(update);observer.observe(element);
  return()=>{element.removeEventListener('loadedmetadata',update);window.removeEventListener('resize',update);observer.disconnect();};
 },[video,data]);
 if(!enabled)return null;
 const referees=nearestReferees(data,time);
 return <div className="referee-layer" style={bounds} aria-label="Observed referee arm outline">
  <svg viewBox="0 0 1000 1000" preserveAspectRatio="none" aria-hidden="true">{referees.map(ref=><g key={ref.track_id}>
   {ref.contour&&<path d={ref.contour.map((p,i)=>`${i?'L':'M'}${p[0]*1000} ${p[1]*1000}`).join(' ')+'Z'} fill="none" stroke="#65e7b5" strokeWidth={1.2} opacity={.65} vectorEffect="non-scaling-stroke"/>}
   {[[5,7,9],[6,8,10]].map((arm,i)=>{
    if(arm.some(k=>!ref.keypoints[k]||ref.keypoints[k][2]<.55))return null;
    const points=arm.map(k=>`${ref.keypoints[k][0]*1000},${ref.keypoints[k][1]*1000}`).join(' '),hand=ref.keypoints[arm[2]];
    return <g key={i}><polyline points={points} fill="none" stroke="#10151c" strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke"/><polyline points={points} fill="none" stroke="#ffd36b" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke"/><circle cx={hand[0]*1000} cy={hand[1]*1000} r={7} fill="none" stroke="#fff1b8" strokeWidth={2} vectorEffect="non-scaling-stroke"/></g>;
   })}
  </g>)}</svg>
 </div>;
}
