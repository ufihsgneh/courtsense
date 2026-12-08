import {useId} from 'react';
const BLUE='#5bafff',RED='#f67679',GOLD='#ffd079',SKIN='#e6c4a5';
const clamp=(v:number)=>Math.max(0,Math.min(1,v));
const mix=(a:number,b:number,t:number)=>a+(b-a)*clamp(t);
export const SCENE_CAPTIONS:Record<string,string[]>={
 stoppage:['Play continues while the game clock runs.','The official signals; play stops. A raised arm alone does not establish the exact call.','Inspect the specific report and restart location. Possession and free throws need separate evidence.'],
 contact:['Both players may occupy legal space.','The defender grabs the moving player’s arm.','A hold that restricts movement is a personal foul.'],
 shooting:['The shooter begins a continuous shooting motion.','The defender hits the shooting forearm.','This example is a missed two-point shot: two free throws.'],
 blocking:['The defender is still outside the driving path.','The defender moves into the path too late.','Illegal body contact impedes the ball handler.'],
 charge:['The defender establishes a legal position.','The ball handler runs into the defender’s torso.','Player-control foul: the opponent receives the ball.'],
 offensive:['Example: a screener moves into an opponent’s path.','The moving screen makes illegal contact.','An offensive foul can be an illegal screen, not only a charge.'],
 loose_ball:['The rebound is loose; neither team controls it.','A player pulls an opponent away from the rebound.','Illegal contact is still a foul while the ball is loose.'],
 technical:['An official penalizes a conduct or procedure issue.','The official forms a T with the hands.','A single technical and its restart follow the competition rules.'],
 double_technical:['Players on opposing teams are charged.','One technical foul is recorded for each player.','Offsetting technical penalties do not create a single-team technical shot.'],
 flagrant:['NBA example: a defender swings toward an opponent.','Unnecessary or excessive contact creates a safety risk.','The applicable flagrant category determines the stronger penalty.'],
 unsportsmanlike:['FIBA example: an opponent starts a fast break.','The defender grabs from behind without a legitimate play on the ball.','This can meet an unsportsmanlike-foul criterion.'],
 travel:['A stationary ball handler has a pivot foot.','The pivot foot lifts before the ball is released to start a dribble.','Without an applicable exception, this is traveling.'],
 double_dribble:['The player completes a legal dribble.','The player catches the ball in both hands, ending the dribble.','Starting a second dribble without an exception is a violation.'],
 carrying:['The hand begins at the side of the dribbling ball.','The hand goes underneath and the ball comes to rest.','Continuing this dribble is carrying.'],
 out_of_bounds:['Blue is the last player to touch the ball.','The ball touches the floor beyond the boundary.','Red receives the throw-in.'],
 backcourt:['Blue has established team control in the frontcourt.','Blue sends the ball back across the centre line.','Blue touches it in the backcourt: a violation in this example.'],
 kick_ball:['The ball travels toward the defender.','The defender deliberately extends a foot into the ball.','Deliberate kicking is a violation; accidental contact is different.'],
 goaltending:['The shot rises and then starts descending toward the basket.','The defender touches the descending ball above the ring.','Defensive goaltending: award the shot’s points in this example.'],
 basket_interference:['The shot is rolling on the ring.','A player touches the ball while it is on the ring.','This is basket interference; the basket outcome follows the rule.'],
 three_seconds:['An attacker stays in the lane with frontcourt team control.','The attacker remains in the lane as the count advances.','Without an applicable exception, this is an offensive three-second violation.'],
 eight_seconds:['A team starts control in the backcourt.','The ball has not reached the frontcourt before eight seconds.','The opponent receives possession.'],
 shot_clock:['The team controls the ball while the shot clock counts down.','The clock runs down while no shot is released.','Shot-clock violation; a timely release and rim contact would change this example.'],
 five_seconds:['The official places the ball at the inbounder’s disposal.','The inbounder continues holding the ball as the official counts.','Five-second throw-in violation: possession changes.'],
 bonus:['Four qualifying team fouls have been charged this period.','A fifth qualifying non-shooting defensive foul occurs.','The example now carries two free throws; team-control and technical fouls differ.'],
};
type Arms=[number,number,number,number,number,number,number,number];
function Player({x,y,color=BLUE,label,number='7',pose='rest',tilt=0,step=0,pivotLift=0,arms}:{x:number;y:number;color?:string;label:string;number?:string;pose?:string;tilt?:number;step?:number;pivotLift?:number;arms?:Arms}){
 let a:Arms=arms||[-28,-30,-29,-8,28,-30,29,-8];
 if(!arms&&pose==='shoot')a=[-23,-83,-8,-105,22,-85,5,-111];
 if(!arms&&pose==='hips')a=[-31,-32,-15,-11,31,-32,15,-11];
 if(!arms&&pose==='t')a=[-31,-89,15,-89,22,-60,10,-89];
 return <g transform={`translate(${x} ${y}) rotate(${tilt})`}>
  <ellipse cy={31} rx={27} ry={5} fill="#050a12" opacity=".26"/>
  <path d={`M-8 -5L${-12-step*5} ${13-pivotLift*.5}L${-18-step*9} ${27-pivotLift}M8 -5L${12+step*5} 13L${18+step*9} 27`} fill="none" stroke={SKIN} strokeWidth={9} strokeLinejoin="round"/>
  <path d={`M${-23-step*9} ${28-pivotLift}h13M${12+step*9} 28h14`} stroke="#e7edf8" strokeWidth={6} strokeLinecap="round"/>
  <path d="M-16 -51Q0 -58 16 -51L13 -10H-13Z" fill={color} stroke="#142032" strokeWidth={1.2}/>
  <path d="M-13 -10h26l2 12H1v-8h-2v8h-14Z" fill={color}/>
  <path d={`M-15 -48L${a[0]} ${a[1]}L${a[2]} ${a[3]}M15 -48L${a[4]} ${a[5]}L${a[6]} ${a[7]}`} fill="none" stroke={SKIN} strokeWidth={7} strokeLinecap="round" strokeLinejoin="round"/>
  <circle cx={a[2]} cy={a[3]} r={4} fill={SKIN}/><circle cx={a[6]} cy={a[7]} r={4} fill={SKIN}/>
  <path d="M-5 -60v8h10v-8" fill={SKIN}/><circle cy={-73} r={12} fill={SKIN}/><path d="M-12 -77Q-9 -91 3 -85Q13 -83 12 -74L7 -80H-5L-11 -72" fill="#273143"/>
  <text y={-26} textAnchor="middle" fill="#112233" opacity=".7" fontSize={16} fontWeight={800}>{number}</text>
  <text y={color===RED?-102:53} textAnchor="middle" fill="#d4deed" fontSize={13}>{label}</text>
 </g>;
}
function Ball({x,y,r=9}:{x:number;y:number;r?:number}){return <g transform={`translate(${x} ${y})`}><circle r={r} fill="#f3a34d" stroke="#5d3926" strokeWidth={1.5}/><path d={`M${-r} 0h${r*2}M0 ${-r}v${r*2}M${-r*.75} ${-r*.65}Q${r*.5} 0 ${-r*.75} ${r*.65}`} stroke="#815028" strokeWidth={1} fill="none"/></g>;}
function TopPlayer({x,y,color=BLUE,label}:{x:number;y:number;color?:string;label:string}){return <g transform={`translate(${x} ${y})`}><ellipse rx={21} ry={12} fill={color} stroke="#172234" strokeWidth={2}/><circle r={11} fill={SKIN}/><text y={34} textAnchor="middle" fill="#d7e0ee" fontSize={13}>{label}</text></g>;}
function Timer({value,expired,label='COUNT'}:{value:string;expired:boolean;label?:string}){return <g transform="translate(90 82)"><rect width={118} height={68} rx={8} fill="#101c28" stroke={expired?RED:'#5b7482'} strokeWidth={2}/><text x={59} y={18} fill="#a7bbca" textAnchor="middle" fontSize={10}>{label}</text><text x={59} y={52} fill={expired?RED:GOLD} textAnchor="middle" fontSize={30} fontWeight={700}>{value}</text></g>;}

export function RuleAnimation({id,progress}:{id:string;progress:number}){
 const uid=useId().replace(/:/g,''),t=clamp(progress),approach=clamp((t-.06)/.38),hit=clamp((t-.4)/.2),after=clamp((t-.65)/.3),phase=t<.36?0:t<.7?1:2;
 const arrowId='arrow'+uid;
 const arrow=(path:string,color=GOLD)=><path d={path} fill="none" stroke={color} strokeWidth={2.5} strokeDasharray="6 5" markerEnd={`url(#${arrowId})`}/>;
 const flash=(x:number,y:number)=><g opacity={t>.37&&t<.8?1:0}><circle cx={x} cy={y} r={19} fill="#f6767950"/><circle cx={x} cy={y} r={13} fill="none" stroke={RED} strokeWidth={2}/><path d={`M${x-23} ${y-15}l-5 -4M${x+22} ${y-14}l5 -5M${x} ${y-25}v-7`} stroke={RED} strokeWidth={2}/></g>;
 const result=(text:string)=><g opacity={after}><rect x={235} y={275} width={250} height={29} rx={5} fill="#113b30" stroke="#386f5c"/><text x={360} y={294} textAnchor="middle" fill="#9ae4c4" fontSize={13} fontWeight={650}>{text}</text></g>;
 let scene:React.ReactNode=null;
 switch(id){
 case 'contact':scene=<>{arrow('M160 247H485')}<Player x={mix(205,345,approach)} y={212} label="Attacker" step={Math.sin(t*15)*.6}/><Player x={420} y={212} color={RED} label="Defender" arms={[-34,-47,mix(-38,-87,hit),-47,27,-30,30,-8]}/>{flash(337,163)}{result('Illegal hold · personal foul')}</>;break;
 case 'shooting':{
  const jump=Math.sin(clamp((t-.18)/.6)*Math.PI)*24;
  const flight=clamp((t-.6)/.28),bounce=clamp((t-.88)/.12);
  scene=<><Player x={350} y={218-jump} label="Shooter" pose={t>.2?'shoot':'rest'}/><Player x={mix(482,409,approach)} y={218} color={RED} label="Defender" arms={[-30,-75,-53,-116,28,-35,28,-10]}/>{arrow('M360 104Q495 10 650 143')}{t>.22&&<Ball x={t<.6?354:mix(354,647,flight)+bounce*35} y={t<.6?107-jump:107-Math.sin(flight*Math.PI)*55+flight*36+bounce*70}/>}{flash(356,110-jump)}{result('Example: missed 2-point shot → 2 FT')}</>;break;}
 case 'blocking':scene=<>{arrow('M110 224H545')}<rect x={412} y={80} width={48} height={160} rx={10} fill={RED} opacity={.1}/><Player x={mix(155,370,approach)} y={213} label="Driver"/><Player x={437} y={mix(122,213,hit)} color={RED} label="Late defender" tilt={hit*5}/>{arrow('M437 72V162',RED)}{flash(400,161)}{result('Defender blocks the driving path')}</>;break;
 case 'charge':scene=<>{arrow('M105 231H460')}<ellipse cx={420} cy={245} rx={35} ry={11} fill="none" stroke="#65d6ae" strokeDasharray="5 3"/><Player x={mix(155,367,approach)} y={213} label="Ball handler" tilt={hit*-8}/><Player x={420+after*18} y={213} color={RED} label="Legal defender" tilt={after*22}/>{flash(399,170)}{result('Player-control charge → opponent ball')}</>;break;
 case 'offensive':scene=<>{arrow('M120 120Q270 65 465 122')}<Ball x={mix(140,270,t)} y={86}/><Player x={mix(285,389,approach)} y={218} label="Moving screen" number="12"/><Player x={446} y={218} color={RED} label="Defender" tilt={hit*11}/>{flash(415,175)}<path d="M270 256H385" stroke={BLUE} strokeWidth={3} strokeDasharray="5 4"/>{result('Example: illegal moving screen')}</>;break;
 case 'loose_ball':scene=<><Ball x={365} y={mix(60,126,t)}/>{arrow('M365 63V109')}<Player x={320} y={220} label="Rebounder" pose="shoot"/><Player x={mix(482,415,approach)} y={220} color={RED} label="Pulling player" arms={[-40,-52,-70,-63,25,-38,18,-15]}/>{flash(345,168)}{result('Pulling during a rebound is illegal')}</>;break;
 case 'technical':scene=<><Player x={235} y={219} label="Player" pose="hips"/><Player x={474} y={219} color="#aeb8c2" number="R" label="Official" pose={t>.28?'t':'rest'}/>{t>.32&&<path d="M444 129h48M484 129v31" stroke={GOLD} strokeWidth={5} strokeLinecap="round"/>}<text x={330} y={102} fill={GOLD} fontSize={19}>T</text>{result('Apply the competition’s technical penalty')}</>;break;
 case 'double_technical':scene=<><Player x={230} y={218} label="Blue player"/><Player x={490} y={218} color={RED} label="Red player"/>{t>.27&&[230,490].map(x=><g key={x}><rect x={x-21} y={69} width={42} height={34} rx={5} fill="#382a36" stroke={RED}/><text x={x} y={93} fill={RED} textAnchor="middle" fontSize={25}>T</text></g>)}{arrow('M285 110H432')}{result('Offsetting penalties · keep proper restart')}</>;break;
 case 'flagrant':scene=<><Player x={340} y={216} label="Opponent" tilt={hit*-18}/><Player x={mix(492,425,approach)} y={216} color={RED} label="Defender" arms={[-32,mix(-85,-42,hit),-78,mix(-110,-48,hit),25,-32,25,-5]}/>{flash(346,162)}<text x={105} y={81} fill={RED} fontSize={13}>NBA · excessive contact example</text>{result('Safety risk → stronger foul penalty')}</>;break;
 case 'unsportsmanlike':scene=<>{arrow('M120 238H625')}<Player x={mix(280,410,approach)} y={215} label="Fast break" step={Math.sin(t*20)}/><Player x={mix(170,315,approach)} y={215} color={RED} label="Grabbing defender" arms={[-26,-34,-28,-12,44,-53,73,-53]}/><Ball x={mix(319,451,approach)} y={180+Math.abs(Math.sin(t*13))*32}/>{flash(mix(280,388,approach),163)}{result('FIBA · no legitimate play on the ball')}</>;break;
 case 'travel':{
  const lift=hit*19,px=345;
  scene=<><ellipse cx={px-18} cy={246} rx={18} ry={9} fill="none" stroke={GOLD} strokeWidth={3}/><Player x={px} y={215} pivotLift={lift} label="Ball handler"/><Ball x={px+27} y={174}/>{arrow('M310 250V211',RED)}<text x={115} y={79} fill={GOLD} fontSize={13}>PIVOT FOOT</text><path d="M176 87L321 237" stroke={GOLD} strokeDasharray="4 4"/>{result('Pivot lifted before starting the dribble')}</>;break;}
 case 'double_dribble':{
  const x=mix(250,440,t),held=t>.33&&t<.66,by=held?169:178+Math.abs(Math.sin(t*25))*62;
  scene=<><Player x={x} y={216} label="Ball handler" arms={held?[-27,-32,10,-43,28,-30,18,-43]:undefined}/><Ball x={x+24} y={by}/>{held&&<rect x={x-18} y={109} width={85} height={22} rx={4} fill="#303f52"/>}{held&&<text x={x+24} y={125} fill={GOLD} textAnchor="middle" fontSize={11}>CAUGHT</text>}{result('Caught the ball → illegal second dribble')}</>;break;}
 case 'stoppage':scene=<><Player x={mix(230,285,Math.min(t,.36)/.36)} y={218} label="Ball handler"/><Ball x={mix(258,313,Math.min(t,.36)/.36)} y={181}/><Player x={480} y={218} color="#bac4cc" label="Official" arms={[-29,-32,-29,-8,22,-70,18,-114]} number=""/><Timer value={phase===0?'3:45':'3:44'} expired={false} label={phase===0?'GAME CLOCK RUNNING':'CLOCK STOPPED'}/>{phase>0&&<text x={410} y={96} fill={GOLD} fontSize={15}>STOP</text>}{result(phase<2?'Observe the official signal':'Restart depends on the specific call')}</>;break;
 case 'carrying':{
  const by=t<.36?180+Math.abs(Math.sin(t*18))*55:181,x=350;
  scene=<><Player x={x} y={216} label="Dribbler" arms={[-25,-31,-28,-5,32,-25,47,t>.36?-26:-42]}/><Ball x={x+47} y={by}/><path d={`M383 ${t>.36?196:165}q15 9 29 0`} fill="none" stroke={RED} strokeWidth={4}/>{arrow('M426 185Q447 158 427 141',RED)}{result('Hand under ball · ball comes to rest')}</>;break;}
 case 'out_of_bounds':scene=<><path d="M110 244H680" stroke="#e0d9b8" strokeWidth={4}/><text x={570} y={270} fill="#91a1b5" fontSize={13}>OUTSIDE</text><Player x={290} y={201} label="Blue last touch"/><Ball x={mix(315,438,approach)} y={mix(164,265,t)}/>{arrow('M325 167L435 260')}{result('Red receives the throw-in')}</>;break;
 case 'backcourt':scene=<><path d="M360 60V263" stroke="#d0d9d9" strokeWidth={3}/><text x={162} y={74} fill="#a6b9cd" fontSize={13}>BACKCOURT</text><text x={445} y={74} fill="#a6b9cd" fontSize={13}>FRONTCOURT</text><TopPlayer x={mix(482,253,approach)} y={168} label="Blue control"/><Ball x={mix(520,282,approach)} y={171}/>{arrow('M499 117H260',RED)}{result('Blue returns the ball illegally')}</>;break;
 case 'kick_ball':scene=<><Player x={400} y={210} color={RED} label="Defender" step={hit*2}/><Ball x={mix(210,425,approach)} y={240}/>{arrow('M218 240H368')}{flash(420,236)}<path d="M438 231l28 -9" stroke={RED} strokeWidth={4}/>{result('Deliberate leg action · opponent ball')}</>;break;
 case 'goaltending':{
  const flight=clamp(t/.72),bx=mix(286,650,flight),by=143-Math.sin(flight*Math.PI)*110;
  scene=<><Player x={270} y={218} label="Shooter" pose="shoot"/><Player x={558} y={208-hit*29} color={RED} label="Defender" pose="shoot"/>{arrow('M285 142Q475 -35 650 143')}<Ball x={bx} y={by}/>{t>.48&&t<.82&&flash(bx,by)}{result('Descending shot touched → award 2 points')}</>;break;}
 case 'basket_interference':scene=<><Player x={596} y={224-hit*28} color={RED} label="Player" arms={[-23,-83,-8,-105,35,-74,mix(25,53,hit),-53]}/><Ball x={648+Math.sin(t*15)*6} y={139}/><ellipse cx={650} cy={146} rx={30} ry={10} fill="none" stroke={GOLD} strokeDasharray="4 3"/>{flash(649,143)}{result('Ball touched while on the ring')}</>;break;
 case 'three_seconds':scene=<><rect x={319} y={85} width={160} height={171} fill="#5bafff20" stroke={BLUE} strokeDasharray="6 4"/><TopPlayer x={399} y={166} label="Attacker in lane"/><Timer value={Math.min(3.6,t*4.5).toFixed(1)} expired={t>3/4.5}/>{result('Offensive lane count exceeded')}</>;break;
 case 'eight_seconds':scene=<><path d="M465 60V258" stroke="#d1dbdf" strokeWidth={3}/><text x={484} y={84} fill="#a6b9cd" fontSize={12}>FRONTCOURT</text><TopPlayer x={mix(255,405,approach)} y={194} label="Still in backcourt"/><Ball x={mix(281,430,approach)} y={205}/><Timer value={String(Math.min(8,Math.floor(t*11)))} expired={t>=8/11}/>{result('Ball did not reach frontcourt in time')}</>;break;
 case 'shot_clock':scene=<><Timer value={String(Math.max(0,Math.ceil(24-t*34)))} expired={t>.7} label="SHOT CLOCK"/><Player x={370} y={220} label="Holding ball"/><Ball x={397} y={179}/>{t>.7&&<path d="M640 83H690V166" fill="none" stroke={RED} strokeWidth={5}/>}<text x={474} y={225} fill="#9aabba" fontSize={12}>No shot released</text>{result('Shot clock expires → opponent ball')}</>;break;
 case 'five_seconds':scene=<><path d="M280 58V264" stroke="#e0d9b8" strokeWidth={4}/><Player x={230} y={223} label="Inbounder"/><Ball x={257} y={180}/><Player x={440} y={223} label="Teammate" number="12"/>{arrow('M278 165Q345 107 420 163')}<Timer value={String(Math.min(5,Math.floor(t*7)))} expired={t>=5/7}/>{result('Five seconds without releasing the pass')}</>;break;
 case 'bonus':scene=<><text x={109} y={77} fill="#bdcbd9" fontSize={14}>QUALIFYING TEAM FOULS</text>{[0,1,2,3,4].map(i=><g key={i}><rect x={110+i*100} y={111} width={73} height={60} rx={7} fill={i<4?'#274c69':t>.4?'#663c45':'#1b2b3b'} stroke={i===4?RED:BLUE}/><text x={146+i*100} y={152} textAnchor="middle" fill={i===4?RED:BLUE} fontSize={28}>{i+1}</text></g>)}{t>.6&&<><Ball x={330} y={226} r={13}/><Ball x={390} y={226} r={13}/></>}{result('5th qualifying defensive team foul → 2 FT')}</>;break;
 default:scene=<text x={360} y={170} textAnchor="middle" fill="#b9c6d7">Choose a rule to see its sequence.</text>;
 }
 return <svg className="rule-animation" viewBox="0 0 720 320" role="img" aria-label={`${id.replace(/_/g,' ')} action sequence`} data-rule={id} data-phase={phase}>
  <defs><marker id={arrowId} markerWidth={7} markerHeight={7} refX={5} refY={3.5} orient="auto"><path d="M0 0L7 3.5L0 7" fill={GOLD}/></marker></defs>
  <rect x={0} y={0} width={720} height={320} rx={8} fill="#14232a"/><path d="M25 264H695M25 30V264M695 30V264" fill="none" stroke="#536966" strokeWidth={2}/>
  {!['backcourt','three_seconds','eight_seconds','bonus'].includes(id)&&<g><path d="M681 87v57" stroke="#a7bec3" strokeWidth={5}/><ellipse cx={650} cy={146} rx={18} ry={5} fill="none" stroke="#e6ad69" strokeWidth={4}/><path d="M634 151l6 25h20l7 -25M640 154l15 21M660 154l-15 21" fill="none" stroke="#9cb1b2" strokeWidth={1.4}/><path d="M669 145h12" stroke="#a7bec3" strokeWidth={3}/></g>}
  <text x={27} y={26} fill="#90a7b0" fontSize={10} letterSpacing={1}>BLUE · OFFENSE</text><text x={545} y={26} fill="#90a7b0" fontSize={10} letterSpacing={1}>RED · DEFENSE</text>
  {scene}
 </svg>;
}
