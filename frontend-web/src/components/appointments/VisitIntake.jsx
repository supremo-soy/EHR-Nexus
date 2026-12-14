import {useState,useEffect,useRef} from 'react';
import {FrontendAPI} from '../../services/api';
import {diagnosticInputIssues,measurementConstraints} from '../../utils/diagnosticInputs';
import { isIdle, RESUMED } from '../../utils/userActivity';

const fields={bp:'Blood pressure (mmHg)',hr:'Heart rate (beats/min)',temp:'Temperature',weight:'Weight (kg)',height:'Height (cm)',measuredBy:'Measured by',measuredAt:'Measurement time (clinic local)',background:'Patient-reported medical background'};
const numericFields = ['hr', 'weight', 'height'];
// '2026-12-14T13:07' (clinic time, set by the server) as 'Dec 14, 2026, 1:07 PM'.
const displayMeasuredAt=value=>{const match=/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(String(value||''));if(!match)return String(value||'');const [,y,m,d,h,min]=match;const hour=Number(h);return `${['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][Number(m)-1]} ${Number(d)}, ${y}, ${hour%12||12}:${min} ${hour<12?'AM':'PM'}`;};
const input = 'block min-h-11 w-full min-w-0 rounded-lg border px-3 py-2 dark:bg-slate-800';

export default function VisitIntake({id,patientId,edit=false,onUse,onClose,onSaved}){
  const [record,setRecord]=useState(null),[values,setValues]=useState({}),[error,setError]=useState(''),[busy,setBusy]=useState(false),[retry,setRetry]=useState(0);
  const useValues = useRef(onUse);
  useEffect(() => { useValues.current = onUse; }, [onUse]);
  const applied = useRef(null);
  const sequence = useRef(0);
  const [checkedAt,setCheckedAt] = useState(null), [reloadable,setReloadable] = useState(true);
  useEffect(()=>{
    let active=true;
    async function load(){
      const version=++sequence.current;
      try {
        const result=await FrontendAPI.visitIntake(id);
        if (!active || version!==sequence.current) return;
        if (result.appointmentId!==id || (!edit && (!patientId || result.patientId!==patientId))) {
          throw new Error('Intake does not match this patient and appointment.');
        }
        if (!edit && result.revision && applied.current !== result.revision && useValues.current) {
          useValues.current(result.values || {});
          applied.current = result.revision;
        }
        setRecord(result); setValues(result.values || {}); setError(''); setCheckedAt(new Date());
      } catch(e) {
        if (active && version===sequence.current) {setError(e.message);setReloadable(true);setRecord(null);}
      }
    }
    const tick=()=>{if(document.visibilityState==='visible'&&!isIdle())load();};
    load(); const timer=edit?null:setInterval(tick,60000); if(!edit)window.addEventListener(RESUMED,tick);
    return ()=>{active=false;sequence.current++;clearInterval(timer);window.removeEventListener(RESUMED,tick);};
  },[id,patientId,edit,retry]);

  async function save(e){
    e.preventDefault();
    const issue=diagnosticInputIssues(values)[0];
    if(issue){setError(issue.message);setReloadable(false);return;}  // a typing check: fix the field, nothing to reload
    setBusy(true);
    try{const measurements = { ...values };
      delete measurements.measuredBy; delete measurements.measuredAt; // the server sets both
      await FrontendAPI.visitIntake(id,{revision:record.revision,values:measurements});
      onSaved?.();}
    catch(e){setError(e.message);setReloadable(true);}finally{setBusy(false);}
  }
  const update=(key,v)=>setValues(prev=>({...prev,[key]:v}));
  return <section className="mb-4 rounded-xl border p-4">
  {error && <p role="alert">{error}{reloadable && <> <button type="button" onClick={()=>setRetry(n=>n+1)}>Reload saved intake</button></>}</p>}
  {!edit && checkedAt && <p>Last checked {checkedAt.toLocaleTimeString()}</p>}
  {!record?(error?null:<p>Loading intake...</p>):edit?<form onSubmit={save} className="space-y-3">
  <p>On file &middot; Blood type: {record.background.bloodType || 'Not recorded'} &middot; Allergies: {String(record.background.allergies || '') || 'Not recorded'} &middot; Chronic conditions: {String(record.background.chronicConditions || '') || 'Not recorded'}</p>
  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
    {Object.entries(fields).filter(([key]) => key !== 'measuredBy' && key !== 'measuredAt').map(([key, label]) => {
      const value = values[key] ?? '';
      const onChange = event => update(key,event.target.value);
      if (key === 'temp') return <div key={key} className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-end gap-2">
        <label className="min-w-0">{label}<input type="text" inputMode="decimal" value={value} onChange={onChange} className={input} /></label>
        <label className="min-w-0">Unit<select aria-label="Temperature unit" value={values.temperatureUnit || 'C'} onChange={event=>update('temperatureUnit',event.target.value)} className={input}><option value="C">&deg;C</option><option value="F">&deg;F</option></select></label>
      </div>;
      if (key === 'background') return <label key={key} className="min-w-0 sm:col-span-2">{label}<textarea rows={3} maxLength={500} className={input + ' resize-y'} value={value} onChange={onChange} /><span className="mt-1 block text-xs text-slate-500">Up to 500 characters</span></label>;
      return <label key={key} className={'min-w-0 ' + (key === 'measuredAt' ? 'sm:col-span-2' : '')}>{label}
        <input className={input} type={key === 'measuredAt' ? 'datetime-local' : numericFields.includes(key) ? 'number' : 'text'}
          {...measurementConstraints(key,values.temperatureUnit)} maxLength={key === 'measuredBy' ? 500 : undefined} value={value} onChange={onChange} />
      </label>;
    })}
  </div>
  <p className="text-sm">Measured by {record.measuringSecretary}</p>
  {/* The server stamps the measurement time when vitals are saved; it cannot be typed or changed. */}
  <p className="text-sm">Measurement time: {values.measuredAt ? displayMeasuredAt(values.measuredAt) : 'set automatically when you save'}</p>
  <div className="flex flex-wrap justify-end gap-2"><button type="button" disabled={busy} onClick={onClose} className="rounded-lg border px-4 py-2">Cancel</button><button disabled={busy} className="rounded-lg bg-blue-600 px-4 py-2 text-white">Save intake</button></div></form>:<><strong>{record.revision?'Front desk intake':'Intake pending'}</strong>{record.revision>0 && <><p>Recorded by {record.recorder} · {new Date(record.recordedAt).toLocaleString()}</p>{Object.entries(fields).filter(([k])=>values[k]).map(([k,label])=><p key={k}>{label}: {k==='measuredAt'?displayMeasuredAt(values[k]):values[k]} {k==='temp' && (values.temperatureUnit || 'C')}</p>)}</>}</>}
  </section>;
}
