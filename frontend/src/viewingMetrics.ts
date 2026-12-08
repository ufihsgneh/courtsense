// Counts visible wall-clock playback, not media duration or measured attention.
export type ViewMode='plain_video'|'court_guide';
export type ViewSnapshot={videoId:string;mode:ViewMode;explanationMode:'timing_aware'|'instant_full';mediaTime:number;rate:number;visible:boolean;playing:boolean;seeking:boolean;waiting:boolean};
export type Identity={user_id:string;participant_id:string;session_id:string};
export type ViewInterval=Identity&{interval_id:string;video_id:string;viewing_mode:ViewMode;explanation_mode:string;sequence:number;client_start:string;client_end:string;elapsed_ms:number;visible_ms:number;playback_ms:number;media_start:number;media_end:number;playback_rate:number;reason:string;dropped_gap_ms:number};
export class ViewingClock{
 private previous:ViewSnapshot|null=null;private at=0;private wall=0;private sequence=0;
 private identity:Identity;private emit:(item:ViewInterval)=>void;private uuid:()=>string;
 constructor(identity:Identity,emit:(item:ViewInterval)=>void,uuid:()=>string=()=>crypto.randomUUID()){this.identity=identity;this.emit=emit;this.uuid=uuid;}
 sample(next:ViewSnapshot,now:number,wall:number,reason='heartbeat',discardProgress=false){
  const prev=this.previous,dt=now-this.at;
  if(prev&&prev.videoId&&dt>0){
   // A delayed/suspended browser cannot establish continuous watching.
   const elapsed=Math.min(dt,2500),gap=dt>2500?dt:0;
   const visible=prev.visible&&!gap?elapsed:0;
   const progress=next.videoId===prev.videoId?next.mediaTime-prev.mediaTime:0;
   const plausible=progress>=0&&progress<=dt/1000*prev.rate+0.25;
   const playback=visible&&prev.playing&&!prev.seeking&&!prev.waiting&&!discardProgress&&plausible?Math.min(visible,progress/prev.rate*1000):0;
   this.emit({...this.identity,interval_id:this.uuid(),sequence:this.sequence++,video_id:prev.videoId,viewing_mode:prev.mode,explanation_mode:prev.explanationMode,client_start:new Date(this.wall).toISOString(),client_end:new Date(Math.max(this.wall,wall)).toISOString(),elapsed_ms:elapsed,visible_ms:visible,playback_ms:Math.max(0,playback),media_start:prev.mediaTime,media_end:next.videoId===prev.videoId?next.mediaTime:prev.mediaTime,playback_rate:prev.rate,reason,dropped_gap_ms:gap});
  }
  this.previous={...next};this.at=now;this.wall=wall;
 }
}
