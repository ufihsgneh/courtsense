import type {PersonData,PersonFrame,TrackedPerson} from './types';
export function nearestFrame(data:PersonData,time:number):PersonFrame|null {
 let lo=0,hi=data.frames.length-1,ix=-1;
 while(lo<=hi){const m=(lo+hi)>>1;if(data.frames[m].time<=time){ix=m;lo=m+1;}else hi=m-1;}
 if(ix<0)return data.frames[0]?.time-time<.08?data.frames[0]:null;
 return time-data.frames[ix].time<=Math.max(.1,1.6/data.sample_fps)?data.frames[ix]:null;
}
export function inside(x:number,y:number,contour:[number,number][]){let value=false;for(let i=0,j=contour.length-1;i<contour.length;j=i++){const a=contour[i],b=contour[j];if((a[1]>y)!==(b[1]>y)&&x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0])value=!value;}return value;}
export type MatchPoint={videoX:number;videoY:number;errorPx?:number;displayWidth?:number;displayHeight?:number};
export type Match={person:TrackedPerson|null;reason:'person'|'empty'|'ambiguous'|'stale';score:number;margin:number;candidates:{id:string;score:number}[]};
/** Integrate a bounded Gaussian uncertainty disk over instance masks, not bounding boxes. */
export function matchPerson(data:PersonData,time:number,point:MatchPoint,previousId:string|null=null,baseline=false):Match{
 const frame=nearestFrame(data,time);if(!frame)return {person:null,reason:'stale',score:0,margin:0,candidates:[]};
 const width=point.displayWidth||data.width,height=point.displayHeight||data.height;
 const sigma=Math.max(4,Math.min(90,(point.errorPx||20)/1.18));
 const kernel=[{dx:0,dy:0,w:4},...Array.from({length:12},(_,i)=>({dx:Math.cos(i*Math.PI/6)*sigma,dy:Math.sin(i*Math.PI/6)*sigma,w:1})),...Array.from({length:12},(_,i)=>({dx:Math.cos(i*Math.PI/6)*sigma*.5,dy:Math.sin(i*Math.PI/6)*sigma*.5,w:2}))];
 const scored=frame.persons.filter(p=>p.confidence>=.4&&p.contour.length>=3).map(person=>{
  const direct=inside(point.videoX,point.videoY,person.contour);
  const mass=baseline?(direct?1:0):kernel.reduce((sum,k)=>sum+(inside(point.videoX+k.dx/width,point.videoY+k.dy/height,person.contour)?k.w:0),0)/40;
  const score=mass*(.65+.35*person.quality)+(person.person_id===previousId&&mass>.2?.055:0);
  return {person,score,direct};
 }).sort((a,b)=>b.score-a.score);
 const best=scored[0],margin=(best?.score||0)-(scored[1]?.score||0),candidates=scored.slice(0,3).map(p=>({id:p.person.person_id,score:p.score}));
 // Empty space must never be filled by indefinitely widening the gaze region.
 if(!best||best.score<.3||(!best.direct&&best.score<.55))return {person:null,reason:'empty',score:best?.score||0,margin,candidates};
 if(margin<.12)return {person:null,reason:'ambiguous',score:best.score,margin,candidates};
 return {person:best.person,reason:'person',score:best.score,margin,candidates};
}
export class SelectionMachine{
 current:string|null=null;candidate:string|null=null;since=0;blank=0;ambiguous=0;last=0;
 reset(){this.current=null;this.candidate=null;this.since=0;this.blank=0;this.ambiguous=0;this.last=0;}
 update(match:Match,now:number){
  if(this.last&&now-this.last>700)this.reset();this.last=now;
  if(match.reason==='stale'){this.reset();return this.current;}
  if(match.reason==='ambiguous'){this.candidate=null;this.since=0;if(!this.ambiguous)this.ambiguous=now;if(now-this.ambiguous>450)this.current=null;return this.current;}
  this.ambiguous=0;
  if(!match.person){this.candidate=null;this.since=0;if(!this.blank)this.blank=now;if(now-this.blank>=220)this.current=null;return this.current;}
  this.blank=0;
  if(this.candidate!==match.person.person_id){this.candidate=match.person.person_id;this.since=now;}
  if(now-this.since>=320)this.current=this.candidate;
  return this.current;
 }
}
export function personAt(data:PersonData|null,time:number,id:string|null){return data&&id?nearestFrame(data,time)?.persons.find(p=>p.person_id===id)||null:null;}
