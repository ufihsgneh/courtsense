import type {EventItem,TrackedPerson} from './types';
export type FocusContext={clipId:string;time:number;eventId:string|null;personId:string|null;person:TrackedPerson|null;shot:number|null;selectionQuality:number|null;interactionMode:'natural'|'following'|'inspecting'};
export function linkedEvent(events:EventItem[],person:TrackedPerson|null,time:number){
 if(!person)return null;const ids=new Set(person.event_ids||[]);
 return events.filter(e=>ids.has(e.event_id)&&e.start_time<=time+.12).sort((a,b)=>b.start_time-a.start_time)[0]||null;
}
export function recentEvent(events:EventItem[],time:number){return events.filter(e=>e.start_time<=time+.1).sort((a,b)=>b.start_time-a.start_time)[0]||null;}
export function snapshot(clipId:string,time:number,person:TrackedPerson|null,eventId:string|null,mode:FocusContext['interactionMode']):FocusContext{
 return {clipId,time,eventId,personId:person?.person_id||null,person:person?JSON.parse(JSON.stringify(person)):null,shot:person?.shot??null,selectionQuality:person?.quality??null,interactionMode:mode};
}
