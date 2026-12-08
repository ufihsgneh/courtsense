import {useEffect,useRef,useState} from 'react';
import {Camera,Check,Download,Eye,Map,RefreshCw,Target,X} from 'lucide-react';
import {EMPTY_GAZE,gazeCSV,locateGaze,videoRect,personPrecisionLimit,AdaptiveGazeFilter} from './gaze';
import {DeepGaze,PersonalRidge,headFeatures} from './deepGaze';
import type {DeepSample} from './deepGaze';
import type {GazeSample,GazeState} from './gaze';

type Engine={params:{faceMeshSolutionPath:string};setGazeListener:(f:(data:{x:number;y:number}|null)=>void)=>Engine;setTracker:(s:string)=>Engine;setRegression:(s:string)=>Engine;saveDataAcrossSessions:(b:boolean)=>Engine;showVideoPreview:(b:boolean)=>Engine;showFaceOverlay:(b:boolean)=>Engine;showFaceFeedbackBox:(b:boolean)=>Engine;showPredictionPoints:(b:boolean)=>Engine;clearData:()=>Promise<void>;begin:()=>Promise<void>;end:()=>void;pause:()=>void;removeMouseEventListeners:()=>void;getTracker:()=>{getPositions:()=>number[][]|null;getEyePatches:(...args:unknown[])=>Promise<unknown>};recordScreenPosition:(x:number,y:number,type:string)=>void};
declare global{interface Window{webgazer?:Engine;}}
let loading:Promise<Engine>|null=null;
let operations:Promise<unknown>=Promise.resolve();
function loadEngine(){
 if(window.webgazer)return Promise.resolve(window.webgazer);
 if(!loading)loading=new Promise<Engine>((resolve,reject)=>{const script=document.createElement('script');script.src='/vendor/webgazer.js';script.onload=()=>window.webgazer?resolve(window.webgazer):reject(new Error('Eye tracker could not initialize'));script.onerror=()=>{loading=null;reject(new Error('Eye tracker could not load'));};document.head.append(script);});
 return loading;
}
function stopEngine(){
 const engine=window.webgazer;
 if(!engine)return;
 engine.pause();engine.removeMouseEventListeners();
 const feed=document.getElementById('webgazerVideoFeed') as HTMLVideoElement|null;
 (feed?.srcObject as MediaStream|null)?.getTracks().forEach(track=>track.stop());
 if(document.getElementById('webgazerVideoContainer')&&document.getElementById('webgazerGazeDot'))engine.end();
}
const targets=[[.08,.12],[.31,.09],[.54,.11],[.77,.09],[.92,.12],[.09,.42],[.5,.5],[.91,.42],[.11,.71],[.35,.88],[.58,.86],[.8,.89],[.92,.7]];
const validationTargets=[[.27,.28],[.72,.34],[.34,.69],[.68,.73]];
type Calibration={mode:'train'|'validate';point:number;clicks:number;started:number;errors:number[];predictions:number[];deepErrors:number[];deepPredictions:number[]};
type GazePoint={x:number;y:number;area:string;videoX:number|null;videoY:number|null;errorPx:number|null};
type Props={active:boolean;open:boolean;onClose:()=>void;onToggle:()=>void;video:React.RefObject<HTMLVideoElement>;clipId:string;onState:(state:GazeState)=>void;onPoint?:(point:GazePoint|null)=>void;onDwell:()=>void;onCalibrate:()=>void;onOptions?:(options:{highlight:boolean;labels:boolean;guidance:boolean;matching:'probabilistic'|'point'})=>void};

export default function EyeTracking({active,open,onClose,onToggle,video,clipId,onState,onPoint,onDwell,onCalibrate,onOptions}:Props){
 const [state,setState]=useState<GazeState>(EMPTY_GAZE),[point,setPoint]=useState<{x:number;y:number}|null>(null),[dot,setDot]=useState(false),[heat,setHeat]=useState(false),[dwell,setDwell]=useState(false),[calibration,setCalibration]=useState<Calibration|null>(null),[retry,setRetry]=useState(0);
 const [deepStatus,setDeepStatus]=useState('Loading local deep model'),[engineChoice,setEngineChoice]=useState('auto'),[comparison,setComparison]=useState<{baseline:number|null;deep:number|null;selected:string}>({baseline:null,deep:null,selected:'WebGazer'}),[highlight,setHighlight]=useState(true),[labels,setLabels]=useState(true),[guidance,setGuidance]=useState(false),[matching,setMatching]=useState<'probabilistic'|'point'>('probabilistic');
 const deep=useRef<DeepGaze|null>(null),deepSample=useRef<DeepSample|null>(null),ridge=useRef(new PersonalRidge()),deepBusy=useRef(false),deepLast=useRef(0),deepTrainStamp=useRef(0),deepValidationStamp=useRef(0),chosen=useRef('WebGazer'),choice=useRef(engineChoice),referenceHead=useRef<number[]|null>(null),headSamples=useRef<number[][]>([]),driftSince=useRef(0),received=useRef(0);choice.current=engineChoice;
 useEffect(()=>{onOptions?.({highlight,labels,guidance,matching});},[highlight,labels,guidance,matching,onOptions]);
 const filter=useRef(new AdaptiveGazeFilter());
 const cameraCanvas=useRef<HTMLCanvasElement>(null),heatCanvas=useRef<HTMLCanvasElement>(null),samples=useRef<GazeSample[]>([]),lastPoint=useRef(0),lastFace=useRef(0),lastStore=useRef(0),lastRender=useRef(0),lastSmooth=useRef<{x:number;y:number}|null>(null),dwellStart=useRef(0),dwellLatch=useRef(false),calib=useRef<Calibration|null>(null),quality=useRef({calibrated:false,error:null as number|null}),cameraReady=useRef(false),latest=useRef({onState,onPoint,onDwell,onCalibrate,clipId,video,open,dwell,heat});
 latest.current={onState,onPoint,onDwell,onCalibrate,clipId,video,open,dwell,heat};
 function publish(next:Partial<GazeState>){setState(old=>{const result={...old,...next};return result;});}
 useEffect(()=>{onState(state);},[state,onState]);
 useEffect(()=>{
  if(!active){setPoint(null);publish({...EMPTY_GAZE});cameraReady.current=false;quality.current={calibrated:false,error:null};calib.current=null;setCalibration(null);lastSmooth.current=null;filter.current.reset();return;}
  let cancelled=false,modelFailed=false;
  void DeepGaze.create().then(model=>{if(cancelled){void model.release();return;}deep.current=model;setDeepStatus('MobileGaze ready · calibrate to compare');}).catch(()=>{if(!cancelled)setDeepStatus('Deep model unavailable · WebGazer baseline active');});
  lastFace.current=0;lastPoint.current=0;
  publish({phase:'loading',message:'Loading eye tracker...',face:false,calibrated:false});
  operations=operations.catch(()=>{}).then(async()=>{
   if(cancelled)return;
   try{
    const resource=await fetch('/vendor/mediapipe/face_mesh/face_mesh.binarypb');
    if(!resource.ok)throw new Error('Face model files are unavailable');
    const engine=await loadEngine();if(cancelled)return;
    engine.params.faceMeshSolutionPath='/vendor/mediapipe/face_mesh';
    engine.saveDataAcrossSessions(false);engine.setTracker('TFFacemesh');engine.setRegression('ridge');await engine.clearData();
    const tracker=engine.getTracker(),getEyes=tracker.getEyePatches.bind(tracker);
    // Face presence must also work before regression has any calibration samples.
    tracker.getEyePatches=async(...args:unknown[])=>{try{const eyes=await getEyes(...args);if(eyes)lastFace.current=performance.now();return eyes;}catch(error){modelFailed=true;if(!cancelled)publish({phase:'error',face:false,message:'Face model could not run. Retry camera.'});return null;}};
    engine.showVideoPreview(false).showFaceOverlay(false).showFaceFeedbackBox(false).showPredictionPoints(false);
    engine.setGazeListener(data=>{
     if(cancelled||modelFailed)return;
     const now=performance.now();
     const positions=engine.getTracker()?.getPositions();
     const feed=document.getElementById('webgazerVideoFeed') as HTMLVideoElement|null;
     if(feed?.videoWidth&&positions&&now-lastFace.current<600){
      const head=headFeatures(positions,feed.videoWidth,feed.videoHeight);
      if(calib.current?.mode==='train'&&head)headSamples.current.push(head);
      if(head&&referenceHead.current&&!calib.current&&quality.current.calibrated){
       const reference=referenceHead.current;
       const shifted=Math.abs(head[4]-reference[4])>.09||Math.abs(head[5]-reference[5])>.1||Math.abs(head[6]-reference[6])>.06||Math.abs(head[0]-reference[0])>.2||Math.abs(head[3]-reference[3])>.22;
       if(shifted){if(!driftSince.current)driftSince.current=now;if(now-driftSince.current>650){quality.current.calibrated=false;latest.current.onPoint?.(null);publish({calibrated:false,message:'Head position changed · recheck calibration'});}}else driftSince.current=0;
      }
      if(deep.current&&!deepBusy.current&&now-deepLast.current>120){
       deepBusy.current=true;deepLast.current=now;
       void deep.current.infer(feed,positions).then(sample=>{if(!cancelled&&sample)deepSample.current=sample;}).catch(()=>{if(!cancelled)setDeepStatus('Deep inference failed · baseline available');}).finally(()=>{deepBusy.current=false;});
      }
     }
     const valid=data&&Number.isFinite(data.x)&&Number.isFinite(data.y);
     if(!valid){if(now-lastFace.current<1500&&positions&&now-lastRender.current>250){lastRender.current=now;publish({phase:'calibrate',face:true,message:quality.current.error!==null?'Validation too imprecise · recalibrate':'Face found · calibrate'});}return;}
     lastPoint.current=now;
     received.current++;
     const estimated=deepSample.current&&now-deepSample.current.at<500?ridge.current.predict(deepSample.current.features):null;
     const useDeep=chosen.current==='MobileGaze';
     if(useDeep&&!estimated&&!calib.current){latest.current.onPoint?.(null);return;}
     const x=useDeep&&estimated?estimated.x*innerWidth:data.x,y=useDeep&&estimated?estimated.y*innerHeight:data.y;
     if(calib.current?.mode==='validate'){
      const target=validationTargets[calib.current.point];
      if(now-calib.current.started>450){
       calib.current.predictions.push(Math.hypot(data.x-innerWidth*target[0],data.y-innerHeight*target[1]));
       if(estimated&&deepSample.current!.at!==deepValidationStamp.current){calib.current.deepPredictions.push(Math.hypot(estimated.x*innerWidth-innerWidth*target[0],estimated.y*innerHeight-innerHeight*target[1]));deepValidationStamp.current=deepSample.current!.at;}
      }
     }
     if(now-lastRender.current<100)return;lastRender.current=now;
     const filtered=filter.current.update(x,y,now),smoothX=filtered.x,smoothY=filtered.y;
     setPoint({x:smoothX,y:smoothY});
     const located=locateGaze(smoothX,smoothY,latest.current.video.current);
     if(!calib.current)latest.current.onPoint?.({x:smoothX,y:smoothY,...located,errorPx:quality.current.error});
     if(quality.current.calibrated&&now-lastStore.current>=180&&!calib.current){
      lastStore.current=now;
      samples.current.push({at:Date.now(),videoTime:latest.current.video.current?.currentTime||0,clip:latest.current.clipId,x:smoothX,y:smoothY,...located,calibrated:true,engine:chosen.current,errorPx:quality.current.error,inferenceMs:chosen.current==='MobileGaze'?deepSample.current?.latency??null:null});
      if(samples.current.length>30000)samples.current.splice(0,5000);
     }
     if(latest.current.dwell&&quality.current.calibrated&&located.area==='Call prompt'){
      if(!dwellStart.current)dwellStart.current=now;
      if(now-dwellStart.current>1200&&!dwellLatch.current){dwellLatch.current=true;latest.current.onDwell();}
     }else{dwellStart.current=0;dwellLatch.current=false;}
     const validSamples=samples.current.filter(s=>s.clip===latest.current.clipId);
     const court=validSamples.filter(s=>s.area==='Court').length;
     publish({phase:quality.current.calibrated?'tracking':'calibrate',message:quality.current.calibrated?'Gaze tracking · look at a person':quality.current.error!==null?'Validation too imprecise · recalibrate':'Face found · calibrate',face:true,calibrated:quality.current.calibrated,area:located.area,samples:validSamples.length,videoShare:validSamples.length?Math.round(court/validSamples.length*100):0,errorPx:quality.current.error});
    });
    await engine.begin();
    engine.removeMouseEventListeners();
    if(cancelled){stopEngine();return;}
    cameraReady.current=true;
    if(!modelFailed)publish({phase:'no_face',message:'Camera ready · looking for face'});lastSmooth.current=null;filter.current.reset();
   }catch(error){if(!cancelled){const name=(error as Error).name;publish({phase:'error',message:name==='NotAllowedError'?'Camera permission denied':name==='NotFoundError'?'No camera found':(error as Error).message||'Camera could not start'});}}
  });
  const monitor=window.setInterval(()=>{
   if(cancelled||!cameraReady.current||modelFailed)return;
   const now=performance.now();
   if(now-lastPoint.current>650){setPoint(null);latest.current.onPoint?.(null);}
   if(now-lastFace.current>3000&&quality.current.calibrated){quality.current.calibrated=false;publish({calibrated:false,message:'Face lost · recheck calibration'});}
   if(now-lastFace.current>1800)publish({phase:'no_face',face:false,message:'Face not found · face the camera'});
   if(calib.current?.mode==='train'&&now-calib.current.started>550&&now-lastFace.current<500)trainPoint();
   if(calib.current?.mode==='validate'&&now-calib.current.started>1800){
    const current=calib.current;
    if(current.predictions.length<3){calib.current=null;setCalibration(null);publish({message:'Not enough eye samples. Recalibrate with your face visible.'});return;}
    const sorted=[...current.predictions].sort((a,b)=>a-b),error=sorted[Math.floor(sorted.length/2)],errors=[...current.errors,error],deepSorted=[...current.deepPredictions].sort((a,b)=>a-b),deepError=deepSorted.length>=3?deepSorted[Math.floor(deepSorted.length/2)]:Infinity,deepErrors=[...current.deepErrors,deepError];
    if(current.point<validationTargets.length-1){const next={...current,point:current.point+1,started:now,errors,predictions:[],deepErrors,deepPredictions:[]};calib.current=next;setCalibration(next);}
    else{
     const sortedErrors=errors.sort((a,b)=>a-b),baselineError=sortedErrors[Math.floor(sortedErrors.length/2)],deepSortedErrors=deepErrors.sort((a,b)=>a-b),deepError=deepErrors.every(Number.isFinite)?deepSortedErrors[Math.floor(deepSortedErrors.length/2)]:Infinity;
     const chooseDeep=choice.current==='deep'||(choice.current==='auto'&&deepError<baselineError);
     const median=chooseDeep?deepError:baselineError;chosen.current=chooseDeep?'MobileGaze':'WebGazer';
     setComparison({baseline:Math.round(baselineError),deep:Number.isFinite(deepError)?Math.round(deepError):null,selected:chosen.current});
     if(headSamples.current.length)referenceHead.current=headSamples.current[0].map((_,i)=>headSamples.current.reduce((sum,h)=>sum+h[i],0)/headSamples.current.length);
     driftSince.current=0;
     quality.current={calibrated:median<=personPrecisionLimit(),error:Number.isFinite(median)?Math.round(median):null};
     calib.current=null;setCalibration(null);
     publish({calibrated:quality.current.calibrated,errorPx:Number.isFinite(median)?Math.round(median):null,message:quality.current.calibrated?'Calibration checked':'Calibration needs another attempt'});
    }
   }
  },200);
  return()=>{cancelled=true;clearInterval(monitor);cameraReady.current=false;const model=deep.current;deep.current=null;deepSample.current=null;if(model)void model.release().catch(()=>{});operations=operations.catch(()=>{}).then(()=>stopEngine());};
 },[active,retry]);
 useEffect(()=>{
  const listener=()=>{quality.current.calibrated=false;publish({calibrated:false,message:'Screen resized · recalibrate'});};
  if(active)window.addEventListener('resize',listener);
  return()=>window.removeEventListener('resize',listener);
 },[active]);
 useEffect(()=>{
  if(!active||!open)return;
  const timer=window.setInterval(()=>{
   const canvas=cameraCanvas.current,feed=document.getElementById('webgazerVideoFeed') as HTMLVideoElement|null;
   if(!canvas||!feed?.videoWidth)return;
   const context=canvas.getContext('2d');if(!context)return;
   context.drawImage(feed,0,0,canvas.width,canvas.height);
   const positions=window.webgazer?.getTracker().getPositions();
   if(positions){context.fillStyle='#58efbe';for(const i of [33,133,159,145,263,362,386,374]){const p=positions[i];if(p){context.beginPath();context.arc(p[0]*canvas.width/feed.videoWidth,p[1]*canvas.height/feed.videoHeight,2,0,Math.PI*2);context.fill();}}}
  },180);
  return()=>clearInterval(timer);
 },[active,open]);
 useEffect(()=>{
  if(!heat)return;
  const timer=setInterval(()=>{
   const canvas=heatCanvas.current,element=video.current;if(!canvas||!element)return;
   const box=videoRect(element);canvas.style.left=box.left+'px';canvas.style.top=box.top+'px';canvas.style.width=box.width+'px';canvas.style.height=box.height+'px';
   canvas.width=720;canvas.height=Math.max(1,Math.round(720*box.height/box.width));
   const context=canvas.getContext('2d');if(!context)return;
   context.clearRect(0,0,canvas.width,canvas.height);
   const points=samples.current.filter(s=>s.clip===clipId&&s.videoX!==null&&s.area==='Court');
   for(const sample of points.slice(-1800)){
    const x=sample.videoX!*canvas.width,y=sample.videoY!*canvas.height,r=23,gradient=context.createRadialGradient(x,y,0,x,y,r);
    gradient.addColorStop(0,'rgba(255,70,58,.045)');gradient.addColorStop(.5,'rgba(255,190,50,.022)');gradient.addColorStop(1,'rgba(255,190,50,0)');context.fillStyle=gradient;context.fillRect(x-r,y-r,r*2,r*2);
   }
  },600);
  return()=>clearInterval(timer);
 },[heat,clipId,video]);
 async function calibrate(){
  latest.current.onCalibrate();quality.current={calibrated:false,error:null};ridge.current.clear();deepTrainStamp.current=0;deepValidationStamp.current=0;headSamples.current=[];referenceHead.current=null;chosen.current='WebGazer';
  await window.webgazer?.clearData();lastSmooth.current=null;filter.current.reset();
  const next:Calibration={mode:'train',point:0,clicks:0,started:performance.now(),errors:[],predictions:[],deepErrors:[],deepPredictions:[]};calib.current=next;setCalibration(next);
 }
 function trainPoint(){
  if(!calib.current||calib.current.mode!=='train'||performance.now()-lastFace.current>1800)return;
  const c=calib.current,target=targets[c.point];window.webgazer?.recordScreenPosition(innerWidth*target[0],innerHeight*target[1],'click');
  const d=deepSample.current;
  if(d&&performance.now()-d.at<450&&d.at!==deepTrainStamp.current){ridge.current.add(d.features,target[0],target[1]);deepTrainStamp.current=d.at;}
  const clicks=c.clicks+1;
  if(clicks>=5&&c.point===targets.length-1)ridge.current.fit();
  const next:Calibration=clicks<5?{...c,clicks}:c.point<targets.length-1?{...c,point:c.point+1,clicks:0,started:performance.now()}:{mode:'validate',point:0,clicks:0,started:performance.now(),errors:[],predictions:[],deepErrors:[],deepPredictions:[]};
  calib.current=next;setCalibration(next);
 }
 function download(){const blob=new Blob([gazeCSV(samples.current)],{type:'text/csv'}),url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download='courtsense-gaze.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 const target=calibration?(calibration.mode==='train'?targets:validationTargets)[calibration.point]:null;
 return <>
  {active&&dot&&point&&state.face&&quality.current.calibrated&&!calibration&&<div className="gaze-cursor" style={{left:point.x,top:point.y}} aria-hidden="true"/>}
  {heat&&<canvas ref={heatCanvas} className="gaze-heatmap" aria-label="Approximate gaze heatmap"/>}
  {open&&<section className="gaze-panel" data-aoi="Eye settings" aria-label="Eye tracking settings"><header><strong><Eye size={15}/>Eye tracking</strong><button className="icon-button" title="Close eye tracking settings" onClick={onClose}><X size={15}/></button></header>
   <p className={'gaze-health '+(state.face?'good':'')}>{state.message}</p><button className="text-button" onClick={onToggle}><Camera size={13}/>{active?'Turn camera off':'Enable camera'}</button>
   {active&&<canvas ref={cameraCanvas} width={224} height={126} className="eye-preview" aria-label="Local camera preview with eye landmarks"/>}
   <p className="quiet">1. Enable camera. 2. Calibrate & check. 3. Close this panel and look at a person. An outline follows your gaze; looking at empty court clears it. Camera stays on this device. Selection becomes available only after validation passes.</p>
   <div className="gaze-stats"><div><span>{state.face?'Detected':'Not detected'}</span><small>Face</small></div><div><span>{state.errorPx===null?'—':state.errorPx+' px'}</span><small>Validation error · required ≤ {Math.round(personPrecisionLimit())} px</small></div><div><span>{state.samples}</span><small>Gaze samples</small></div><div><span>{state.samples?state.videoShare+'%':'—'}</span><small>Court share</small></div></div>
   <button className="text-button primary" disabled={!active||!cameraReady.current} onClick={calibrate}><Target size={14}/>{state.calibrated?'Recalibrate':'Calibrate & check'}</button>{state.calibrated&&<button className="text-button primary" onClick={onClose}><Eye size={14}/>Start gaze selection</button>}
   {state.phase==='error'&&<button className="text-button" onClick={()=>setRetry(n=>n+1)}><RefreshCw size={13}/>Retry camera</button>}
   <label className="setting-row"><span>Estimator</span><select aria-label="Gaze estimator" value={engineChoice} onChange={e=>{setEngineChoice(e.target.value);quality.current.calibrated=false;publish({calibrated:false,message:'Estimator changed · recalibrate'});}}><option value="auto">Best validated</option><option value="baseline">WebGazer baseline</option><option value="deep">MobileGaze deep</option></select></label>
   <p className="quiet">{deepStatus}. Camera images stay on this device.</p>
   {comparison.baseline!==null&&!state.calibrated&&<p className="quiet calibration-help">Validation did not meet person-selection precision. Keep the camera at eye level, improve face lighting, keep your head comfortable and still, then recalibrate.</p>}
   <div className="gaze-comparison"><span>WebGazer: {comparison.baseline===null?'Not checked':comparison.baseline+' px'}</span><span>MobileGaze: {comparison.deep===null?'Not checked':comparison.deep+' px'}</span><strong>Selected: {comparison.selected}</strong></div>
   <label className="setting-row"><span>Selection method</span><select aria-label="Gaze matching method" value={matching} onChange={e=>setMatching(e.target.value as 'probabilistic'|'point')}><option value="probabilistic">Uncertainty-aware</option><option value="point">Point baseline</option></select></label>
   <label className="setting-row"><span>Gaze highlight</span><input type="checkbox" checked={highlight} onChange={e=>setHighlight(e.target.checked)}/></label>
   <label className="setting-row"><span>Role labels</span><input type="checkbox" checked={labels} onChange={e=>setLabels(e.target.checked)}/></label>
   <label className="setting-row"><span>Viewing guidance</span><input type="checkbox" checked={guidance} onChange={e=>setGuidance(e.target.checked)}/></label>
   {cameraReady.current&&comparison.baseline!==null&&<button className="text-button" onClick={()=>{latest.current.onCalibrate();quality.current.calibrated=false;const next:Calibration={mode:'validate',point:0,clicks:0,started:performance.now(),errors:[],predictions:[],deepErrors:[],deepPredictions:[]};calib.current=next;setCalibration(next);}}>Recheck calibration</button>}
   <label className="setting-row"><span><Target size={13}/>Show gaze point</span><input type="checkbox" checked={dot} onChange={e=>setDot(e.target.checked)}/></label>
   <label className="setting-row"><span><Map size={13}/>Show heatmap</span><input type="checkbox" checked={heat} disabled={!state.samples&&!heat} onChange={e=>setHeat(e.target.checked)}/></label>
   <label className="setting-row"><span><Eye size={13}/>Look at a call to expand</span><input type="checkbox" checked={dwell} disabled={!state.calibrated} onChange={e=>setDwell(e.target.checked)}/></label>
   <div className="gaze-area"><span>Looking at</span><strong>{state.face&&state.calibrated?state.area:'Calibrate first'}</strong></div>
   <button className="text-button" disabled={!samples.current.length} onClick={download}><Download size={13}/>Export gaze CSV</button>
   {!active&&<p className="quiet"><Camera size={12}/> Enable eye tracking in the toolbar to start.</p>}
  </section>}
  {calibration&&target&&<div className="calibration-layer" role="dialog" aria-modal="true" aria-label="Gaze calibration"><div className="calibration-heading"><strong>{calibration.mode==='train'?'Keep looking at each target until it moves':'Keep looking at each validation target'}</strong><span>{calibration.mode==='train'?`${calibration.point+1} / ${targets.length} · ${calibration.clicks} / 5 samples`:`Validation ${calibration.point+1} / ${validationTargets.length}`}</span><p>{state.face?'Keep your head comfortable and still.':'Face not found. Face the camera before continuing.'}</p><button className="text-button" onClick={()=>{calib.current=null;setCalibration(null);}}>Cancel</button></div>
   <div role="img" aria-label="Calibration target" className={'calibration-target '+(calibration.mode==='validate'?'validation':'')} style={{left:target[0]*100+'%',top:target[1]*100+'%'}} title="Calibration target">{calibration.mode==='train'?5-calibration.clicks:<Check size={16}/>}</div>
  </div>}
 </>;
}
