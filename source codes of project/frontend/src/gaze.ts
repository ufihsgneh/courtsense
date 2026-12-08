export type GazeSample = { at: number; videoTime: number; clip: string; x: number; y: number; videoX: number | null; videoY: number | null; area: string; calibrated: boolean; engine?:string;errorPx?:number|null;inferenceMs?:number|null };
export type GazeState = { phase: 'off'|'loading'|'no_face'|'calibrate'|'tracking'|'error'; message: string; face: boolean; calibrated: boolean; area: string; samples: number; videoShare: number; errorPx: number | null };
export const EMPTY_GAZE: GazeState = { phase:'off',message:'Camera off',face:false,calibrated:false,area:'None',samples:0,videoShare:0,errorPx:null };

export function videoRect(video: HTMLVideoElement) {
  const box=video.getBoundingClientRect();
  const aspect=(video.videoWidth||16)/(video.videoHeight||9);
  const width=Math.min(box.width,box.height*aspect),height=width/aspect;
  return { left:box.left+(box.width-width)/2,top:box.top+(box.height-height)/2,width,height };
}

export function locateGaze(x:number,y:number,video:HTMLVideoElement|null) {
  let area='Outside video';
  for(const node of Array.from(document.querySelectorAll<HTMLElement>('[data-aoi]')).reverse()) {
    const b=node.getBoundingClientRect();
    if(b.width&&b.height&&x>=b.left&&x<=b.right&&y>=b.top&&y<=b.bottom){area=node.dataset.aoi||'Interface';break;}
  }
  if(!video)return {area,videoX:null,videoY:null};
  const b=videoRect(video),inside=x>=b.left&&x<=b.left+b.width&&y>=b.top&&y<=b.top+b.height;
  if(area==='Outside video'&&inside)area='Court';
  return {area,videoX:inside?(x-b.left)/b.width:null,videoY:inside?(y-b.top)/b.height:null};
}

export function gazeCSV(samples:GazeSample[]) {
  return ['timestamp_ms,video_time_s,clip,screen_x,screen_y,video_x,video_y,area,calibrated,engine,validation_error_px,inference_ms',...samples.map(s=>[Math.round(s.at),s.videoTime.toFixed(3),s.clip,Math.round(s.x),Math.round(s.y),s.videoX?.toFixed(5)??'',s.videoY?.toFixed(5)??'',s.area,s.calibrated,s.engine||'WebGazer',s.errorPx??'',s.inferenceMs??''].join(','))].join('\n');
}

export function personPrecisionLimit(){return Math.max(45,Math.min(innerWidth,innerHeight)*.085);}

// Speed-adaptive exponential filter: steady eyes are smoothed; saccades remain responsive.
export class AdaptiveGazeFilter {
 private last:{x:number;y:number;at:number}|null=null;
 reset(){this.last=null;}
 update(x:number,y:number,at:number){
  const p=this.last;if(!p){this.last={x,y,at};return {x,y};}
  const dt=Math.max(.008,Math.min(.2,(at-p.at)/1000));
  const speed=Math.hypot(x-p.x,y-p.y)/dt;
  const cutoff=1.2+.008*speed,alpha=1/(1+1/(2*Math.PI*cutoff*dt));
  this.last={x:p.x+alpha*(x-p.x),y:p.y+alpha*(y-p.y),at};return this.last;
 }
}
