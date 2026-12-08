import {useEffect,useRef,useState} from 'react';
import {ExternalLink,Pause,Play,RotateCcw} from 'lucide-react';
import {RuleAnimation,SCENE_CAPTIONS} from './RuleAnimation';
import type {Rule} from './types';

export default function RuleScene({rules,initial,onRuleChange}:{rules:Rule[];initial:string;onRuleChange?:(id:string)=>void}){
 const [selected,setSelected]=useState(initial),[running,setRunning]=useState(()=>!matchMedia('(prefers-reduced-motion: reduce)').matches),[progress,setProgress]=useState(0),[details,setDetails]=useState(false);
 const last=useRef(0),rule=selected==='unknown'?null:rules.find(r=>r.id===selected)||rules[0];
 useEffect(()=>{setSelected(initial);setProgress(0);last.current=0;},[initial]);
 useEffect(()=>{setProgress(0);last.current=0;},[selected]);
 useEffect(()=>{
  if(!running)return;
  let frame=0;
  const tick=(now:number)=>{if(last.current)setProgress(t=>(t+Math.min(70,now-last.current)/8500)%1);last.current=now;frame=requestAnimationFrame(tick);};
  frame=requestAnimationFrame(tick);return()=>{cancelAnimationFrame(frame);last.current=0;};
 },[running]);
 if(!rule)return <section className="rule-pane"><p className="quiet">The specific call is not established in this replay. Choose a rule to explore its teaching example.</p><label className="rule-select"><span>Rule reference</span><select aria-label="Rule topic" value="unknown" onChange={e=>{setSelected(e.target.value);onRuleChange?.(e.target.value);}}><option value="unknown" disabled>Choose a teaching example</option>{rules.map(r=><option key={r.id} value={r.id}>{r.title}</option>)}</select></label></section>;
 const step=progress<.36?0:progress<.7?1:2,captions=SCENE_CAPTIONS[rule.id]||rule.steps.map(s=>s.text);
 return <section className="rule-pane" aria-label="Rule example">
  <label className="rule-select"><span>Rule example</span><select aria-label="Rule topic" value={rule.id} onChange={e=>{setSelected(e.target.value);onRuleChange?.(e.target.value);}}>{rules.map(r=><option value={r.id} key={r.id}>{r.title}</option>)}</select></label>
  <div className="animation-legend"><span><i className="blue-dot"/>Offense</span><span><i className="red-dot"/>Defense</span><span><i className="gold-dot"/>Ball / path</span></div>
  <RuleAnimation id={rule.id} progress={progress}/>
  <div className="scene-controls"><button className="icon-button" title={running?'Pause animation':'Play animation'} onClick={()=>setRunning(!running)}>{running?<Pause size={15}/>:<Play size={15}/>}</button><button className="icon-button" title="Replay animation" onClick={()=>{setProgress(0);last.current=0;}}><RotateCcw size={14}/></button><input type="range" min={0} max={1} step={.005} value={progress} aria-label="Animation progress" onChange={e=>{setRunning(false);setProgress(Number(e.target.value));}}/><span>{step+1}/3</span></div>
  <div className="scene-steps">{['Setup','Action','Outcome'].map((s,i)=><button key={s} aria-pressed={step===i} onClick={()=>{setRunning(false);setProgress([.18,.53,.9][i]);}}><span>{i+1}</span>{s}</button>)}</div>
  <p className="scene-caption" aria-live="off">{captions[step]}</p>
  <button className="rule-detail-toggle" aria-expanded={details} onClick={()=>setDetails(!details)}>{details?'Less detail':'Rule details & source'}</button>
  {details&&<div className="rule-reading"><p>{rule.detail}</p><p><strong>Penalty:</strong> {rule.penalty}</p><a href={rule.url} target="_blank" rel="noreferrer">Official rule reference<ExternalLink size={11}/></a><small>Teaching example; it does not reconstruct this replay.</small></div>}
 </section>;
}
