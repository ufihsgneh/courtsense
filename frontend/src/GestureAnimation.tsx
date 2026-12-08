import {useRef,useState} from 'react';
/** Canonical teaching poses. Never reconstructs an unobserved call from video. */
const SIGNALS:Record<string,{title:string;hint:string;kind:string}>={
 raised_hand:{title:'Raised open hand',hint:'Open palm stops the clock. This alone does not identify the violation.',kind:'stop'},
 raised_arm:{title:'Raised arm',hint:'Arm position alone is insufficient to identify a specific call.',kind:'stop'},
 foul_signal:{title:'Foul signal',hint:'A raised clenched fist stops the clock for a foul.',kind:'foul'},
 blocking:{title:'Blocking',hint:'Both hands on the hips indicate a blocking foul.',kind:'block'},
 offensive_foul:{title:'Team control foul',hint:'A clenched fist points toward the offending team’s basket.',kind:'offense'},
 technical:{title:'Technical foul',hint:'Two open hands form a T in front of the chest.',kind:'technical'},
 travel:{title:'Traveling',hint:'Closed fists rotate around one another.',kind:'travel'},
 traveling:{title:'Traveling',hint:'Closed fists rotate around one another.',kind:'travel'},
 double_dribble:{title:'Illegal dribble',hint:'Open palms move up and down alternately.',kind:'dribble'},
 out_of_bounds:{title:'Direction of play',hint:'An extended index finger indicates the direction of play.',kind:'direction'},
 direction:{title:'Direction of play',hint:'An extended index finger indicates the direction of play.',kind:'direction'},
 report:{title:'Official action',hint:'A specific signal has not been established for this frame.',kind:'unknown'}
};
function Hand({x,y,angle=0,pose='open'}:{x:number;y:number;angle?:number;pose?:string}){
 return <g transform={`translate(${x} ${y}) rotate(${angle})`} fill="#ebc5a5" stroke="#775d4e" strokeWidth=".8" strokeLinejoin="round">
  {pose==='fist'?<><path d="M-8 8L-9-1Q-11-9-7-11Q-4-13-2-10Q0-15 3-12Q7-14 9-10Q13-11 13-5L12 5Q10 10 6 12L-4 12Z"/><path d="M-7-1Q1-5 8-1L7 4Q1 3-4 6M-3-10V-5M3-11V-5M8-9V-4" fill="none"/></>:
  pose==='point'?<><path d="M-7 10L-8-1Q-10-7-6-8L-3-5L-3-26Q-2-30 1-28L3-7Q9-11 11-4L11 4Q10 11 5 13L-5 13Z"/><path d="M3-5L8-3M3 0L9 2M-6-4L-3 2" fill="none"/></>:
  <><path d="M-7 12L-9 4L-18-8Q-20-12-17-13Q-15-14-13-10L-7-5L-9-25Q-9-29-6-29Q-4-29-4-25L-2-10L-3-33Q-2-37 1-35L3-11L4-30Q5-34 8-31L7-9L10-23Q12-27 14-23L12-3L12 4Q11 10 6 13Z"/><path d="M-5 3Q0-1 7 1M-2 6Q3 3 7 5M-7-18L-4-18M-2-25H2M5-23H8M10-17H13" fill="none"/></>}
 </g>;
}
export default function GestureAnimation({signalType}:{signalType:string}){
 const svg=useRef<SVGSVGElement>(null),[running,setRunning]=useState(true);
 const s=SIGNALS[signalType]||SIGNALS.report,k=s.kind;
 const left=k==='block'?'M169 95L141 120L162 145':k==='technical'?'M169 95L143 104L186 88':k==='travel'?'M169 95L149 117L183 115':k==='dribble'?'M169 95L146 124L157 132':'M169 95L147 118L150 148';
 const right=k==='stop'||k==='foul'?'M207 95L223 68L218 40':k==='block'?'M207 95L235 120L214 145':k==='offense'||k==='direction'?'M207 95L237 96L270 96':k==='technical'?'M207 95L220 114L195 108':k==='travel'?'M207 95L224 107L197 101':k==='dribble'?'M207 95L231 113L229 123':'M207 95L228 120L226 148';
 return <div className="canonical-signal"><svg ref={svg} className="gesture-animation" viewBox="0 0 360 226" role="img" aria-label={s.title+' teaching animation'}>
 <defs><linearGradient id="refUniform" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#f4f6f8"/><stop offset=".5" stopColor="#aab8c2"/><stop offset="1" stopColor="#647786"/></linearGradient><linearGradient id="skinShade" x1="0" x2="1"><stop stopColor="#c99473"/><stop offset=".5" stopColor="#f0c8a4"/><stop offset="1" stopColor="#d3a27f"/></linearGradient><radialGradient id="spot"><stop stopColor="#355462"/><stop offset="1" stopColor="#101f29"/></radialGradient><marker id="gestureArrow" markerWidth="5" markerHeight="5" refX="3" refY="2.5" orient="auto"><path d="M0 0L5 2.5L0 5Z" fill="#f4d38b"/></marker></defs>
 <rect width="360" height="226" rx="8" fill="url(#spot)"/><path d="M25 198H335M55 226L140 156M310 226L235 156" stroke="#91aab7" strokeOpacity=".12" fill="none"/><ellipse cx="189" cy="213" rx="51" ry="7" fill="#030b12" opacity=".45"/>
 <text x="15" y="22" fontSize="12" fontWeight="600" fill="#f8d77c">{s.title}</text><text x="15" y="39" fontSize="9" fill="#93adbc">REFEREE SIGNAL GUIDE</text>
 <path d="M174 145L170 208M202 145L207 208" stroke="#293644" strokeWidth="18" strokeLinecap="round"/>
 <path d="M166 92Q188 83 210 92L215 148Q188 157 161 148Z" fill="url(#refUniform)" stroke="#91a4af"/>
 <path d="M166 92L178 89L175 108L164 110ZM200 89L210 92L212 110L201 107Z" fill="#26343f"/><path d="M180 90Q188 104 198 90" fill="none" stroke="#243847" strokeWidth="1.3"/><path d="M188 101V116" stroke="#243847" strokeWidth="1.3"/><rect x="185" y="114" width="7" height="4" rx="1.5" fill="#283a48"/><path d="M185 77V91M193 77V91" stroke="#ebc5a5" strokeWidth="7"/>
 <ellipse cx="189" cy="65" rx="14" ry="17" fill="url(#skinShade)"/><path d="M175 62Q171 42 189 46Q205 45 203 59Q191 50 175 62" fill="#4b4340"/>
 <path d="M179 61Q182 59 185 61M192 61Q195 59 198 61" stroke="#665145" strokeWidth="1.1" fill="none"/><circle cx="183" cy="64" r="1.1" fill="#35404a"/><circle cx="195" cy="64" r="1.1" fill="#35404a"/><path d="M189 65L187 70L190 71M185 75Q189 77 193 74" fill="none" stroke="#a5755a" strokeWidth=".8"/><path d={left} stroke="url(#skinShade)" strokeWidth="10" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
 <g className={'canonical-arm '+k}>{k!=='unknown'&&<animateTransform attributeName="transform" type="rotate" values={k==='dribble'?'0 208 95;7 208 95;0 208 95':k==='offense'?'0 208 95;-5 208 95;0 208 95':'0 208 95;2 208 95;0 208 95'} dur="2.3s" repeatCount="indefinite"/>}<path d={right} stroke="url(#skinShade)" strokeWidth="10" fill="none" strokeLinecap="round" strokeLinejoin="round"/>
 {['stop','foul'].includes(k)?<Hand x={218} y={35} pose={k==='foul'?'fist':'open'}/>:['direction','offense'].includes(k)?<Hand x={277} y={96} angle={90} pose={k==='direction'?'point':'fist'}/>:k==='technical'?<Hand x={194} y={101} pose="open"/>:k==='block'?<Hand x={211} y={141} angle={180}/>:k==='dribble'?<Hand x={230} y={127} angle={90}/>:k==='travel'?<Hand x={193} y={101} angle={-90} pose="fist"/>:<Hand x={226} y={150} angle={180}/>}</g>
 {k==='technical'?<Hand x={184} y={84} angle={90}/>:k==='block'?<Hand x={164} y={141} angle={180}/>:k==='travel'?<g><animateTransform attributeName="transform" type="rotate" values="0 188 110;12 188 110;0 188 110" dur="2s" repeatCount="indefinite"/><Hand x={183} y={115} angle={90} pose="fist"/></g>:k==='dribble'?<Hand x={157} y={136} angle={90}/>:<Hand x={150} y={152} angle={180}/>}
 {k==='travel'&&<path d="M174 102C162 86 214 85 212 103M210 115C222 130 169 129 170 114" fill="none" stroke="#f4d38b" strokeWidth="1.4" strokeDasharray="3 3" markerEnd="url(#gestureArrow)"/>}
 {k==='direction'&&<path d="M281 113H312" stroke="#f4d38b" markerEnd="url(#gestureArrow)"/>}
 </svg><div className="signal-teaching-controls"><span>Standard referee demonstration</span><button aria-label={running?'Pause signal animation':'Play signal animation'} onClick={()=>{const element=svg.current;if(!element)return;if(running){element.pauseAnimations?.();}else element.unpauseAnimations?.();setRunning(!running);}}>{running?'Pause':'Play'}</button><button aria-label="Restart signal animation" onClick={()=>{svg.current?.setCurrentTime?.(0);svg.current?.unpauseAnimations?.();setRunning(true);}}>Replay</button></div><p className="canonical-caption">{s.hint}</p></div>;
}
