/** MobileGaze (L2CS family), trained on Gaze360. All camera inference stays in this browser. */
type Tensor={data:Float32Array;dims:number[]};
type Session={inputNames:string[];outputNames:string[];inputMetadata?:{shape?:number[];dimensions?:number[]}[];run:(feeds:Record<string,unknown>)=>Promise<Record<string,Tensor>>;release:()=>Promise<void>};
type Ort={env:{wasm:{numThreads:number;wasmPaths:string;proxy:boolean}};Tensor:new(type:string,data:Float32Array,dims:number[])=>unknown;InferenceSession:{create:(path:string,options:object)=>Promise<Session>}};
declare global{interface Window{ort?:Ort}}
let runtime:Promise<Ort>|null=null;
export function loadRuntime(){if(window.ort)return Promise.resolve(window.ort);return runtime??=new Promise<Ort>((resolve,reject)=>{const script=document.createElement('script');script.src='/vendor/ort/ort.wasm.min.js';script.onload=()=>window.ort?resolve(window.ort):reject(Error('Gaze runtime unavailable'));script.onerror=()=>{runtime=null;reject(Error('Gaze runtime could not load'));};document.head.append(script);});}
function angle(logits:Float32Array){const max=Math.max(...logits);let sum=0,total=0;for(let i=0;i<logits.length;i++){const e=Math.exp(logits[i]-max);sum+=e;total+=e*i;}return (total/sum*4-180)*Math.PI/180;}
export function headFeatures(p:number[][],width:number,height:number){
 if(p.length<468)return null;
 const left=p[33],right=p[263],nose=p[1],chin=p[152],top=p[10],distance=Math.hypot(right[0]-left[0],right[1]-left[1]);if(distance<25)return null;
 const cx=(left[0]+right[0])/2,cy=(left[1]+right[1])/2;
 return [(nose[0]-cx)/distance,(nose[1]-cy)/distance,(nose[2]||0)/distance,Math.atan2(right[1]-left[1],right[0]-left[0]),cx/width,cy/height,distance/width,(chin[1]-top[1])/height];
}
export class DeepGaze{
 private canvas=document.createElement('canvas');
 private ort:Ort;private session:Session;readonly size:number;
 private constructor(ort:Ort,session:Session,size:number){this.ort=ort;this.session=session;this.size=size;this.canvas.width=size;this.canvas.height=size;}
 static async create(){const ort=await loadRuntime();ort.env.wasm.numThreads=1;ort.env.wasm.proxy=false;ort.env.wasm.wasmPaths='/vendor/ort/';const session=await ort.InferenceSession.create('/vendor/gaze/mobileone_s0_gaze.onnx',{executionProviders:['wasm'],graphOptimizationLevel:'all'});const meta=session.inputMetadata?.[0];const dims=meta?.shape||meta?.dimensions;const size=dims?.[2]||448;return new DeepGaze(ort,session,size);}
 async infer(video:HTMLVideoElement,p:number[][]){
  const started=performance.now(),head=headFeatures(p,video.videoWidth,video.videoHeight);if(!head)return null;
  const xs=p.slice(0,468).map(v=>v[0]),ys=p.slice(0,468).map(v=>v[1]);let x=Math.min(...xs),y=Math.min(...ys),w=Math.max(...xs)-x,h=Math.max(...ys)-y;
  // Same RGB/ImageNet normalisation as upstream ONNX inference; no camera upload.
  x=Math.max(0,x-w*.05);y=Math.max(0,y-h*.05);w=Math.min(video.videoWidth-x,w*1.1);h=Math.min(video.videoHeight-y,h*1.1);
  const ctx=this.canvas.getContext('2d',{willReadFrequently:true});if(!ctx||w<30||h<30)return null;ctx.drawImage(video,x,y,w,h,0,0,this.size,this.size);
  const pixels=ctx.getImageData(0,0,this.size,this.size).data,n=this.size*this.size,tensor=new Float32Array(n*3),means=[.485,.456,.406],stds=[.229,.224,.225];
  for(let c=0;c<3;c++)for(let i=0;i<n;i++)tensor[c*n+i]=(pixels[i*4+c]/255-means[c])/stds[c];
  const output=await this.session.run({[this.session.inputNames[0]]:new this.ort.Tensor('float32',tensor,[1,3,this.size,this.size])});
  const yaw=angle(output[this.session.outputNames[0]].data),pitch=angle(output[this.session.outputNames[1]].data);
  return {features:[yaw,pitch,yaw*pitch,yaw*yaw,pitch*pitch,...head],head,yaw,pitch,latency:performance.now()-started,at:performance.now()};
 }
 release(){return this.session.release();}
}
export type DeepSample=NonNullable<Awaited<ReturnType<DeepGaze['infer']>>>;
/** Regularised personal screen mapping; training targets and validation targets stay separate. */
export class PersonalRidge{
 rows:{features:number[];x:number;y:number}[]=[];mean:number[]=[];scale:number[]=[];weights:number[][]=[];
 clear(){this.rows=[];this.weights=[];}
 add(features:number[],x:number,y:number){if(features.every(Number.isFinite))this.rows.push({features:[...features],x,y});}
 fit(){
  if(this.rows.length<25)return false;const n=this.rows[0].features.length;
  this.mean=Array.from({length:n},(_,i)=>this.rows.reduce((s,r)=>s+r.features[i],0)/this.rows.length);
  this.scale=this.mean.map((m,i)=>Math.max(.005,Math.sqrt(this.rows.reduce((s,r)=>s+(r.features[i]-m)**2,0)/this.rows.length)));
  const size=n+1,matrix=Array.from({length:size},(_,i)=>Array.from({length:size+2},(_,j)=>i===j?(i===0?.0001:3):0));
  for(const row of this.rows){const f=this.vector(row.features);for(let i=0;i<size;i++){for(let j=0;j<size;j++)matrix[i][j]+=f[i]*f[j];matrix[i][size]+=f[i]*row.x;matrix[i][size+1]+=f[i]*row.y;}}
  for(let col=0;col<size;col++){let pivot=col;for(let r=col+1;r<size;r++)if(Math.abs(matrix[r][col])>Math.abs(matrix[pivot][col]))pivot=r;[matrix[pivot],matrix[col]]=[matrix[col],matrix[pivot]];const value=matrix[col][col];if(Math.abs(value)<1e-9)return false;for(let j=col;j<size+2;j++)matrix[col][j]/=value;for(let r=0;r<size;r++)if(r!==col){const k=matrix[r][col];for(let j=col;j<size+2;j++)matrix[r][j]-=k*matrix[col][j];}}
  this.weights=matrix.map(r=>r.slice(size));return true;
 }
 private vector(f:number[]){return [1,...f.map((v,i)=>(v-this.mean[i])/this.scale[i])];}
 predict(f:number[]){if(!this.weights.length)return null;const v=this.vector(f);const out=[0,0];this.weights.forEach((w,i)=>{out[0]+=w[0]*v[i];out[1]+=w[1]*v[i];});return out.every(Number.isFinite)?{x:out[0],y:out[1]}:null;}
}
