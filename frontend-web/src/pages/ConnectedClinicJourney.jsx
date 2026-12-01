import { useEffect, useRef, useState } from 'react';
import { ArrowRight, Building2, CalendarDays, Check, CircleCheck, HeartPulse, LockKeyhole, Pause, Play, RotateCcw, UserRound } from 'lucide-react';
import './ConnectedClinicJourney.css';

const roles = [
  { id: 'patient', label: 'Patient', subtitle: 'A simpler next step', icon: UserRound, position: 'patient' },
  { id: 'secretary', label: 'Secretary', subtitle: 'A clearer front desk', icon: CalendarDays, position: 'secretary' },
  { id: 'doctor', label: 'Doctor', subtitle: 'The complete picture', icon: HeartPulse, position: 'doctor' },
  { id: 'admin', label: 'Clinic Admin', subtitle: 'Clear clinic oversight', icon: Building2, position: 'admin' },
];

const scenes = [
  { role: 'patient', eyebrow: '01 / THE FIRST CONNECTION', title: 'A visit starts with a choice.', description: 'Choose an appointment for Alex, then confirm it to follow the visit through the clinic.', action: 'Confirm appointment', status: 'Choosing an appointment time', event: 'Appointment confirmed', detail: 'Patient selection reaches the reception queue.' },
  { role: 'secretary', eyebrow: '02 / A WARM WELCOME', title: 'The front desk is already in the loop.', description: 'The appointment is now in the reception queue. Check Alex in to let the doctor know that the patient has arrived.', action: 'Check in patient', status: 'Appointment confirmed', event: 'Patient checked in', detail: 'The doctor can now see that Alex has arrived.' },
  { role: 'doctor', eyebrow: '03 / CONTEXT BEFORE CARE', title: 'One record. A clearer patient story.', description: 'The doctor reviews the visit and prepares a sample consultation note. Edit the draft, then save it.', action: 'Save consultation draft', status: 'Ready for consultation', event: 'Demo draft prepared', detail: 'A sample consultation draft joins the visit timeline.' },
  { role: 'admin', eyebrow: '04 / THE RIGHT PERSPECTIVE', title: 'Connected care needs clear boundaries.', description: 'The clinic administrator reviews the visit status. Clinical notes are not shown in this admin view.', action: 'Complete review', status: 'Consultation draft prepared', event: 'Operational review complete', detail: 'The sample visit is accounted for without exposing its note.' },
];

const sampleSlots = ['Tue · 09:30 AM', 'Tue · 11:00 AM', 'Wed · 02:00 PM'];
const defaultNote = 'This is a sample follow-up visit. The sample history has been reviewed. This draft is for demonstration purposes only.';

export default function ConnectedClinicJourney() {
  const [stage, setStage] = useState(0);
  const sceneHeading = useRef(null);
  const lastStage = useRef(0);
  const [slot, setSlot] = useState(sampleSlots[0]);
  const [note, setNote] = useState(defaultNote);
  const [paused, setPaused] = useState(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const complete = stage === scenes.length;
  const scene = scenes[Math.min(stage, scenes.length - 1)];
  const activeRole = complete ? null : scene.role;

  useEffect(() => {
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
    const update = event => setPaused(event.matches);
    preference.addEventListener('change', update);
    return () => preference.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    if (lastStage.current !== stage) {
      sceneHeading.current?.focus({ preventScroll: true });
      lastStage.current = stage;
    }
  }, [stage]);
  const tiltCard = event => {
    if (paused || event.pointerType !== 'mouse' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const box = event.currentTarget.getBoundingClientRect();
    event.currentTarget.style.setProperty('--card-rx', `${(.5 - (event.clientY - box.top) / box.height) * 7}deg`);
    event.currentTarget.style.setProperty('--card-ry', `${((event.clientX - box.left) / box.width - .5) * 7}deg`);
  };
  const settleCard = event => {
    event.currentTarget.style.setProperty('--card-rx', '0deg');
    event.currentTarget.style.setProperty('--card-ry', '0deg');
  };
  const moveGlow = event => {
    if (event.pointerType !== 'mouse') return;
    const area = event.currentTarget.getBoundingClientRect();
    event.currentTarget.style.setProperty('--glow-x', `${event.clientX - area.left}px`);
    event.currentTarget.style.setProperty('--glow-y', `${event.clientY - area.top}px`);
  };
  const reset = () => { setStage(0); setSlot(sampleSlots[0]); setNote(defaultNote); };


  return (
    <div className="nx-journey" id="connected-visit" data-motion={paused ? 'paused' : 'playing'}>

      <div className="nx-journey-stage">
        <div className="nx-journey-topline"><h2 className="nx-journey-inline-title">See <span>Nexus</span> in action.</h2><div><span className="nx-journey-fictional">DEMO DATA</span><button type="button" aria-label={paused ? 'Resume visual effects' : 'Pause visual effects'} aria-pressed={paused} onClick={() => setPaused(value => !value)}>{paused ? <Play size={13} aria-hidden="true" /> : <Pause size={13} aria-hidden="true" />}<span>{paused ? 'Resume motion' : 'Pause motion'}</span></button></div></div>

        <div className="nx-journey-main">
          <div className="nx-journey-map" aria-label="Four connected portal perspectives" onPointerMove={moveGlow}>
            <div className="nx-journey-stardust" aria-hidden="true">{Array.from({ length: 48 }, (_, index) => <i key={index} style={{ '--dust-x': `${(index * 37 + 11) % 100}%`, '--dust-y': `${(index * 61 + 7) % 100}%`, '--dust-size': `${index % 7 === 0 ? 4 : index % 3 === 0 ? 3 : 2}px`, '--dust-delay': `${index * -.73}s`, '--dust-duration': `${11 + index % 9}s`, '--dust-drift': `${index % 2 === 0 ? 25 : -25}px` }} />)}</div>
            <div className="nx-journey-orbit" aria-hidden="true" />
            <svg className="nx-journey-wires" viewBox="0 0 700 470" fill="none" preserveAspectRatio="none" aria-hidden="true">
              <defs><linearGradient id="nx-journey-wire" x1="0" y1="0" x2="700" y2="470" gradientUnits="userSpaceOnUse"><stop stopColor="#e89a96" /><stop offset=".5" stopColor="#c5d2b6" /><stop offset="1" stopColor="#e89a96" /></linearGradient></defs>
              {['M150 95H260Q300 95 300 150V235H350', 'M550 95H440Q400 95 400 150V235H350', 'M550 375H440Q400 375 400 320V235H350', 'M150 375H260Q300 375 300 320V235H350'].map((path, index) => <g key={path}><path className="nx-journey-wire-base" d={path} /><path className={`nx-journey-wire-flow ${stage > index || activeRole === roles[index].id ? 'is-connected' : ''}`} d={path} pathLength="100" style={{ '--wire-delay': `${index * -.9}s` }} /></g>)}
            </svg>
            {roles.map(({ id, label, subtitle, icon: Icon, position }, index) => <button type="button" key={id} className={`nx-journey-node nx-node-${position} ${activeRole === id ? 'is-active' : ''} ${stage > index ? 'is-completed' : ''}`} onPointerMove={tiltCard} onPointerLeave={settleCard} onClick={() => setStage(index)} aria-label={`Open the ${label} demo step`} aria-pressed={activeRole === id} aria-controls="nx-clinic-workspace"><span className="nx-node-top"><span className="nx-node-symbol"><Icon size={20} strokeWidth={1.6} aria-hidden="true" /></span><span>{stage > index ? <Check size={13} aria-label="Demo step completed" /> : `0${index + 1}`}</span></span><strong>{label}</strong><span className="nx-node-subtitle">{subtitle}</span><span className="nx-node-open">Open workspace <ArrowRight size={11} aria-hidden="true" /></span></button>)}

            <div className={`nx-journey-patient ${complete ? 'is-complete' : ''}`} onPointerMove={tiltCard} onPointerLeave={settleCard}>
              <div className="nx-journey-patient-top"><span>THE SHARED VISIT</span><LockKeyhole size={12} aria-hidden="true" /></div>
              <span className="nx-journey-patient-avatar"><UserRound size={26} strokeWidth={1.2} aria-hidden="true" /></span>
              <strong>Alex Rivera</strong><span className="nx-journey-patient-id">PATIENT / DEMO 001</span>
              <span className="nx-journey-visit-time"><CalendarDays size={12} aria-hidden="true" />{slot}</span>
              <div className="nx-journey-patient-status" role="status">{complete ? <CircleCheck size={13} aria-hidden="true" /> : <span />}{complete ? 'Demo complete' : scene.status}</div>
              <svg viewBox="0 0 220 35" className="nx-journey-mini-pulse" fill="none" aria-hidden="true"><path d="M0 20H65L76 12L86 28L99 4L112 32L126 15L136 20H220" /></svg>
            </div>
          </div>

          <div className="nx-journey-director" id="nx-clinic-workspace">
            <div className="nx-journey-director-head"><span>{complete ? 'THE CONNECTION IS COMPLETE' : scene.eyebrow}</span><span className="nx-journey-step-count">{String(stage).padStart(2, '0')} / 04</span></div>
            <div className="nx-journey-progress" aria-label={`${stage} of 4 demo actions completed`}>{scenes.map((item, index) => <span key={item.role} className={stage > index ? 'is-done' : stage === index ? 'is-current' : ''} />)}</div>
            <div className="nx-journey-scene" key={stage}>
              {complete ? <><span className="nx-journey-success-icon"><CircleCheck size={32} strokeWidth={1.3} aria-hidden="true" /></span><h3 ref={sceneHeading} tabIndex={-1}>Four perspectives.<br /><em>One connected visit.</em></h3><p>You have guided a sample visit through booking, check-in, consultation, and administrative review.</p><div className="nx-journey-recap"><span><Check size={13} aria-hidden="true" /> Appointment selected</span><span><Check size={13} aria-hidden="true" /> Patient arrival recorded</span><span><Check size={13} aria-hidden="true" /> Consultation draft prepared</span><span><Check size={13} aria-hidden="true" /> Operations reviewed</span></div><button type="button" className="nx-journey-primary" onClick={reset}><RotateCcw size={15} aria-hidden="true" />Try it again</button></> : <><h3 ref={sceneHeading} tabIndex={-1}>{scene.title}</h3><p>{scene.description}</p>
                {stage === 0 && <fieldset className="nx-journey-slots"><legend>CHOOSE AN APPOINTMENT TIME</legend>{sampleSlots.map(time => <button key={time} type="button" aria-pressed={slot === time} onClick={() => setSlot(time)}>{time}{slot === time && <Check size={12} aria-hidden="true" />}</button>)}</fieldset>}
                {stage === 1 && <div className="nx-journey-arrival"><span className="nx-journey-arrival-icon"><UserRound size={20} aria-hidden="true" /></span><div><strong>Alex Rivera</strong><span>{slot} · Follow-up</span></div><span>Expected</span></div>}
                {stage === 2 && <label className="nx-journey-note">YOUR CONSULTATION DRAFT<textarea value={note} onChange={event => setNote(event.target.value)} maxLength={300} rows={4} /><span>{note.length}/300 characters · Stored only in this preview</span></label>}
                {stage === 3 && <div className="nx-journey-boundaries"><span><CircleCheck size={14} aria-hidden="true" /> Appointment status <strong>Visible</strong></span><span><CircleCheck size={14} aria-hidden="true" /> Patient check-in <strong>Visible</strong></span><span><LockKeyhole size={14} aria-hidden="true" /> Clinical notes <strong>Not shown</strong></span></div>}
                <button type="button" className="nx-journey-primary" onClick={() => setStage(value => Math.min(value + 1, scenes.length))}>{scene.action}<ArrowRight size={15} aria-hidden="true" /></button>
              </>}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}


