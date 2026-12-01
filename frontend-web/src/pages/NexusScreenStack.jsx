import { useRef } from 'react';
import { Building2, CalendarDays, Check, HeartPulse, Layers3, LockKeyhole, UserRound } from 'lucide-react';
import './NexusScreenStack.css';

const screens = [
  { role:'Doctor', icon:HeartPulse, title:'The whole story.\nBefore the first question.', description:'Appointments, patient context, and consultation notes in one organized workspace.', heading:'Good morning, Doctor.', section:'Your appointment queue', stats:[['03','Appointments'],['01','Ready to see you'],['02','Upcoming']], rows:[['Alex Rivera','09:30 AM','Ready'],['Mia Santos','10:00 AM','Scheduled'],['Noah Cruz','10:30 AM','Scheduled']], color:'#d98c7f', label:'Clinical workspace', nav:['Overview','Patient records','Consultations'] },
  { role:'Patient', icon:UserRound, title:'Your next step.\nA little clearer.', description:'A personal view of upcoming appointments and the information that matters to you.', heading:'Welcome back, Alex.', section:'Your care timeline', stats:[['01','Upcoming visit'],['02','Past visits'],['01','Care workspace']], rows:[['Follow-up visit','Tuesday, 09:30','Upcoming'],['Consultation','Sample past visit','Completed'],['Visit summary','Sample document','Available']], color:'#aabb8f', label:'Patient experience', nav:['My overview','Appointments','My records'] },
  { role:'Secretary', icon:CalendarDays, title:'A calmer front desk.\nA smoother day.', description:'A clear schedule and reception queue to keep every handoff moving in the right direction.', heading:'A new day at the clinic.', section:'Reception and check-in', stats:[['03','Today’s visits'],['01','Expected arrival'],['02','Later today']], rows:[['Alex Rivera','First in queue','Expected'],['Mia Santos','Second in queue','Scheduled'],['Noah Cruz','Third in queue','Scheduled']], color:'#b9b5d0', label:'Clinic coordination', nav:['Clinic schedule','Reception','Appointments'] },
  { role:'Clinic Admin', icon:Building2, title:'One clinic.\nA shared direction.', description:'A dedicated view of the organization, its team, and the responsibilities that connect them.', heading:'Your clinic, connected.', section:'People and responsibilities', stats:[['03','Team accounts'],['02','Sample roles'],['01','Demo clinic']], rows:[['Demo Doctor','Clinical team','Active'],['Demo Reception','Front desk','Active'],['Demo Manager','Administration','Active']], color:'#d5b58b', label:'Organization & access', nav:['Clinic overview','Team access','Clinic settings'] },
];

function PortalScreen({screen}) {
  return <><span className="nx-deck-window"><span><i/><i/><i/></span><span>ehr nexus / {screen.role.toLowerCase()}</span><span><LockKeyhole size={9} aria-hidden="true"/> FICTIONAL PREVIEW</span></span><span className="nx-deck-ui"><span className="nx-deck-sidebar"><img src="/brand/ehr-nexus-logo.png" alt="" width="120" height="40"/><span className="nx-deck-nav-label">{screen.role.toUpperCase()} PORTAL</span>{screen.nav.map((item,i)=><span key={item} className={i===0?'is-selected':''}><span/>{item}</span>)}<span className="nx-deck-sidebar-foot"><span className="nx-deck-avatar">NX</span>Nexus Demo Clinic</span></span><span className="nx-deck-content"><span className="nx-deck-topbar">YOUR WORKSPACE<span>DEMO / 001</span></span><strong className="nx-deck-greeting">{screen.heading}</strong><span className="nx-deck-subtitle">An overview of a fictional day at the clinic.</span><span className="nx-deck-stats">{screen.stats.map(([value,label])=><span key={label}><strong>{value}</strong><span>{label}</span><span className="nx-deck-stat-bars" aria-hidden="true">{[32,50,38,70,58,85,66].map((h,i)=><i key={i} style={{height:h+'%'}}/>)}</span></span>)}</span><span className="nx-deck-table-title">{screen.section}<span>Sample data</span></span><span className="nx-deck-table">{screen.rows.map(([name,time,status])=><span key={name}><span className="nx-deck-person"><span>{name.split(' ').map(w=>w[0]).slice(0,2).join('')}</span><strong>{name}</strong></span><span>{time}</span><span className="nx-deck-chip">{status}</span></span>)}</span><span className="nx-deck-notice"><Check size={12} aria-hidden="true"/> Clear roles. Shared context. Connected care.</span></span></span></>;
}

export default function NexusScreenStack({ active = 0, onActiveChange }) {
  const setActive = onActiveChange;
  const moveStackGlow = event => {
    if (event.pointerType !== 'mouse' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const box = event.currentTarget.getBoundingClientRect();
    event.currentTarget.style.setProperty('--stack-glow-x', `${event.clientX - box.left}px`);
    event.currentTarget.style.setProperty('--stack-glow-y', `${event.clientY - box.top}px`);
  };
  const stageRef=useRef(null);
  const current=screens[active];
  const tilt=event=>{
    if(event.pointerType!=='mouse'||window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
    const box=event.currentTarget.getBoundingClientRect();
    stageRef.current.style.setProperty('--deck-tilt-y',((event.clientX-box.left)/box.width-.5)*8+'deg');
    stageRef.current.style.setProperty('--deck-tilt-x',(.5-(event.clientY-box.top)/box.height)*6+'deg');
    stageRef.current.style.setProperty('--deck-light-x',(event.clientX-box.left)/box.width*100+'%');
  };
  const settle=()=>{stageRef.current.style.setProperty('--deck-tilt-y','0deg');stageRef.current.style.setProperty('--deck-tilt-x','0deg');};
  return <section className="nx-screen-stack" id="screen-stack" onPointerMove={moveStackGlow} aria-labelledby="nx-stack-title" style={{'--deck-accent':current.color}}>
    <div className="nx-stack-topline"><span><Layers3 size={15} aria-hidden="true"/> A DIFFERENT PERSPECTIVE</span></div>
    <div className="nx-stack-heading"><h2 id="nx-stack-title">Nexus has many sides.<br/><span>Explore every layer.</span></h2></div>
    <div className="nx-stack-stage" ref={stageRef} onPointerMove={tilt} onPointerLeave={settle}>
      <span className="nx-stack-watermark" aria-hidden="true">NEXUS</span><div className="nx-stack-ground" aria-hidden="true"/>
      <div className="nx-deck-perspective">{screens.map((screen,i)=>{const depth=(i-active+screens.length)%screens.length;return <button type="button" key={screen.role} className={`nx-deck-panel ${depth===0?'is-front':''}`} style={{'--deck-depth':depth,'--panel-accent':screen.color,zIndex:10-depth}} aria-label={`Bring the ${screen.role} screen to the front`} aria-pressed={depth===0} onClick={()=>setActive(i)} tabIndex={depth===0?0:-1}><span className="nx-deck-layer-edge">{screen.role}<span>0{i+1}</span></span><span className="nx-deck-screen"><PortalScreen screen={screen}/></span></button>;})}</div>

      <span className="nx-stack-interaction-hint">MOVE YOUR POINTER TO EXPLORE THE DEPTH</span>
    </div>
    <div className="nx-stack-bottom"><div className="nx-stack-selector" role="group" aria-label="Choose a portal to bring forward">{screens.map(({role,icon:RoleIcon},i)=><button type="button" key={role} aria-pressed={active===i} onClick={()=>setActive(i)}><RoleIcon size={16} aria-hidden="true"/>{role}<span>0{i+1}</span></button>)}</div></div>
  </section>;
}
