import {useState,useEffect,useRef} from 'react';
import {FrontendAPI} from '../../services/api';
import {diagnosticInputIssues,measurementConstraints} from '../../utils/diagnosticInputs';

const fields={bp:'Blood pressure (mmHg)',hr:'Heart rate (beats/min)',temp:'Temperature',weight:'Weight (kg)',height:'Height (cm)',measuredBy:'Measured by',measuredAt:'Measurement time (clinic local)',background:'Patient-reported medical background'};
export default function VisitIntake({id,patientId,edit=false,onUse,onClose}){
  const [record,setRecord]=useState(null),[values,setValues]=useState({}),[error,setError]=useState(''),[busy,setBusy]=useState(false),[retry,setRetry]=useState(0);
  const sequence = useRef(0);
  const [checkedAt,setCheckedAt] = useState(null);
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
        setRecord(result); setValues(result.values || {}); setError(''); setCheckedAt(new Date());
      } catch(e) {
        if (active && version===sequence.current) {setError(e.message);setRecord(null);}
      }
    }
    load(); const timer=edit?null:setInterval(load,30000);
    return ()=>{active=false;sequence.current++;clearInterval(timer);};
  },[id,patientId,edit,retry]);

  async function importVitals(){
    const version=++sequence.current;
    setBusy(true);
    try {
      const fresh=await FrontendAPI.visitIntake(id);
      if(version!==sequence.current) return;
      if(!patientId || fresh.patientId!==patientId || fresh.appointmentId!==id) throw new Error('Intake does not match this visit.');
      setCheckedAt(new Date()); setRecord(fresh); setValues(fresh.values || {});
      if(fresh.revision!==record.revision) {
        setError('Intake changed. Review the updated measurements before importing.');
        return;
      }
      onUse(fresh.values || {});
    } catch(e) {
      if(version===sequence.current){setRecord(null);setError(e.message);}
    } finally {setBusy(false);}
  }
  async function save(e){
    e.preventDefault();
    const issue=diagnosticInputIssues(values)[0];
    if(issue){setError(issue.message);return;}
    setBusy(true);
    try{await FrontendAPI.visitIntake(id,{revision:record.revision,values});onClose();}
    catch(e){setError(e.message);}finally{setBusy(false);}
  }
  const update=(key,v)=>setValues(prev=>({...prev,[key]:v}));
  return <section className="mb-4 rounded-xl border p-4">
  {error && <p role="alert">{error} <button type="button" onClick={()=>setRetry(n=>n+1)}>Reload saved intake</button></p>}
  {!edit && checkedAt && <p>Last checked {checkedAt.toLocaleTimeString()}</p>}
  {!record?(error?null:<p>Loading intake...</p>):edit?<form onSubmit={save} className="space-y-3">
  <p>On file ? Blood type: {record.background.bloodType || 'Not recorded'} ? Allergies: {String(record.background.allergies || '') || 'Not recorded'} ? Chronic conditions: {String(record.background.chronicConditions || '') || 'Not recorded'}</p>
  <div className="grid gap-3 sm:grid-cols-2">{Object.entries(fields).map(([k,label])=><label key={k}>{label}<input className="block w-full rounded-lg border p-2 dark:bg-slate-800" type={k==='measuredAt'?'datetime-local':['hr','temp','weight','height'].includes(k)?'number':'text'} {...measurementConstraints(k,values.temperatureUnit)} value={values[k]||''} onChange={e=>update(k,e.target.value)}/></label>)}
  <label>Temperature unit <select value={values.temperatureUnit || 'C'} onChange={e=>update('temperatureUnit',e.target.value)}><option>C</option><option>F</option></select></label></div>
  <button disabled={busy} className="rounded-lg bg-blue-600 px-4 py-2 text-white">Save intake</button></form>:<><strong>{record.revision?'Front desk intake':'Intake pending'}</strong>{record.revision>0 && <><p>Recorded by {record.recorder} ? {new Date(record.recordedAt).toLocaleString()}</p>{Object.entries(fields).filter(([k])=>values[k]).map(([k,label])=><p key={k}>{label}: {values[k]} {k==='temp' && (values.temperatureUnit || 'C')}</p>)}<button type="button" className="text-blue-700 underline" disabled={busy} onClick={importVitals}>Use intake in empty vitals fields</button></>}</>}
  </section>;
}
