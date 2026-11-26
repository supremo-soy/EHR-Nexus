import LoadingRows from '../components/ui/LoadingRows';
import { useState, useEffect, useRef } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { consultationPath } from '../utils/consultationQueue';
import { Search, UserPlus, FileText, Phone, Mail, Users, RefreshCw, ChevronLeft, ChevronRight, LoaderCircle, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../components/ui/ToastProvider';
import NewPatientModal from '../components/patients/NewPatientModal';
import MedicalRecordDrawer from '../components/patients/MedicalRecordDrawer';
import Modal from '../components/ui/Modal';
import { FrontendAPI } from '../services/api';
import { formatClinicalAge } from '../utils/clinicalFormatters';
import { patientName, patientDate, patientVisit } from '../utils/patientDirectory';
import { medicalRecordNumber } from '../utils/recordPresentation';
import { clinicalNoteText } from '../utils/patientDiagnoses';

const muted = 'text-slate-500 dark:text-slate-400';
const quiet = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700';
const input = 'min-h-11 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:outline-hidden focus:ring-2 focus:ring-blue-500/30 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-200';
const statuses = ['Active', 'Critical', 'Inactive'];
const value = raw => typeof raw === 'string' && raw.trim() && !/^(n\/a|unknown)$/i.test(raw.trim()) ? raw.trim() : 'Not recorded';

function Identity({ patient }) {
  const name = patientName(patient);
  const initials = name === 'Patient name unavailable' ? '?' : name.split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase();
  const problems = Array.isArray(patient.activeProblems) ? patient.activeProblems.map(clinicalNoteText).filter(Boolean) : [];
  return <div className="flex min-w-0 items-start gap-3">
    <span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-xs font-semibold text-blue-600 dark:bg-blue-900/20 dark:text-blue-300">{initials}</span>
    <div className="min-w-0"><p className="break-words text-[15px] font-semibold text-slate-900 dark:text-slate-100">{name}</p>
      {medicalRecordNumber(patient) && <p className={'mt-1 text-[11px] ' + muted}>MRN: {medicalRecordNumber(patient)}</p>}
      {problems.length > 0 && <div className="mt-2 flex flex-wrap gap-1">{problems.slice(0, 2).map((problem, index) => <span key={index} title={problem} className="max-w-40 truncate rounded-md border border-slate-200 px-1.5 py-0.5 text-[10px] text-slate-500 dark:border-slate-600 dark:text-slate-300">{problem}</span>)}{problems.length > 2 && <span className={'text-[10px] ' + muted}>+{problems.length - 2} more</span>}</div>}
    </div>
  </div>;
}
function Contact({ patient }) {
  return <div className={'min-w-0 space-y-1.5 text-sm ' + muted}><p className="flex items-start gap-2"><Phone size={13} className="mt-0.5 shrink-0" aria-hidden="true" /><span className="break-all">{value(patient.contactNumber || patient.phone)}</span></p>{value(patient.email) !== 'Not recorded' && <p className="flex items-start gap-2"><Mail size={13} className="mt-0.5 shrink-0" aria-hidden="true" /><span className="break-all">{patient.email}</span></p>}</div>;
}
function Demographics({ patient }) {
  const gender = { male: 'Male', female: 'Female', other: 'Other' }[String(patient.gender || '').toLowerCase()] || 'Not recorded';
  const age = formatClinicalAge(patient);
  return <div className={'space-y-1 text-sm ' + muted}><p>{['Age unverified', 'Unknown age'].includes(age) ? 'Age not confirmed' : age}</p><p>{gender}</p>{patient.dob && <p className="text-[11px]">DOB: {patientDate(patient.dob)}</p>}</div>;
}
function Status({ patient, disabled, saving, onChange }) {
  const current = statuses.find(status => status.toLowerCase() === String(patient.status || '').toLowerCase()) || '';
  return <div><select aria-label={'Status for ' + patientName(patient)} value={current} disabled={disabled} onChange={event => onChange(patient, event.target.value)} className="min-h-9 max-w-full rounded-lg border border-slate-200 bg-white px-2 text-xs font-medium text-slate-700 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-200">{!current && <option value="">Not recorded</option>}{statuses.map(status => <option key={status}>{status}</option>)}</select>{saving && <p role="status" className={'mt-1 text-[11px] ' + muted}>Saving status...</p>}</div>;
}
function RecordAction({ patient, onOpen }) {
  return <button type="button" aria-label={'Open record for ' + patientName(patient)} onClick={() => onOpen({ ...patient, name: patientName(patient) })} className="inline-flex min-h-9 items-center justify-center gap-1.5 whitespace-nowrap rounded-lg px-2 text-xs font-semibold text-blue-600 hover:bg-blue-50 focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-blue-500 dark:text-blue-300 dark:hover:bg-slate-700"><FileText size={15} aria-hidden="true" />Open record</button>;
}

function LinkedPatientRecord({ patientId, onClose, onStartConsultation }) {
  const [patient, setPatient] = useState(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const record = await FrontendAPI.getPatient(patientId);
        // The server may resolve a merged patient ID to its canonical record.
        if (typeof record?.id !== 'string' || !record.id) throw new Error('Patient record unavailable');
        if (active) setPatient({ ...record, name: patientName(record) });
      } catch {
        if (active) setError(true);
      }
    };
    load();
    return () => { active = false; };
  }, [patientId, attempt]);
  if (patient) return <MedicalRecordDrawer isOpen onClose={onClose} patient={patient} onStartConsultation={onStartConsultation} />;
  return <Modal isOpen title="Patient record" onClose={onClose}>
    <div className="space-y-3 p-5">
      {error ? <>
        <p role="alert">The linked patient record could not be opened.</p>
        <button type="button" className={quiet} onClick={() => { setError(false); setAttempt(value => value + 1); }}>Retry patient record</button>
      </> : <><p role="status">Loading patient record…</p><LoadingRows /></>}
    </div>
  </Modal>;
}

function Directory() {
  const { currentUser } = useAuth();
  const { addToast } = useToast();
  const location = useLocation();
  const navigate = useNavigate();
  const startConsultation = patient => navigate(consultationPath(patient.id, null, 'overview'));
  const linkedId = location.state?.patientRecordId;
  const uid = currentUser?.uid;
  const [search, setSearch] = useState(''), [status, setStatus] = useState('All'), [gender, setGender] = useState('All');
  const [pageSize, setPageSize] = useState(20), [cursors, setCursors] = useState([null]), [refresh, setRefresh] = useState(0);
  const [page, setPage] = useState(null), [loading, setLoading] = useState(true), [error, setError] = useState(null);
  const [isNewPatientOpen, setIsNewPatientOpen] = useState(false), [selected, setSelected] = useState(null), [savingId, setSavingId] = useState(null);
  const active = useRef(false), mutation = useRef(false), previousSearch = useRef('');
  const cursor = cursors.at(-1), query = search.trim();
  const signature = JSON.stringify([uid, query, status, gender, pageSize, cursor, refresh]);
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  useEffect(() => {
    let current = true;
    const load = async () => {
      setLoading(true); setError(null);
      try {
        const result = await FrontendAPI.getPatients({ paginate: true, pageSize, search: query, status, gender, ...(cursor ? { startAfter: cursor } : {}) });
        if (!Array.isArray(result?.patients) || typeof result.hasMore !== 'boolean' || (result.hasMore && (!result.patients.length || typeof result.nextCursor !== 'string' || !result.nextCursor || result.nextCursor === cursor))) throw new Error('This directory page could not be confirmed. Reload the directory.');
        if (current) setPage({ ...result, signature });
      } catch (cause) { if (current) setError({ ...cause, message: cause.message || 'The directory could not be loaded. Please retry.', signature }); }
      finally { if (current) setLoading(false); }
    };
    const changed = previousSearch.current !== query; previousSearch.current = query;
    const timer = changed ? setTimeout(load, 300) : null;
    if (!changed) load();
    return () => { current = false; if (timer) clearTimeout(timer); };
  }, [signature, query, uid, status, gender, pageSize, cursor]);
  const currentError = error?.signature === signature ? error : null;
  const waiting = !currentError && (loading || page?.signature !== signature);
  const patients = page?.signature === signature && !currentError ? page.patients : [];
  const reset = () => setCursors([null]);
  const reload = () => { reset(); setRefresh(count => count + 1); };
  const clear = () => { setSearch(''); setStatus('All'); setGender('All'); reset(); };
  const filtered = query || status !== 'All' || gender !== 'All';
  const changeStatus = async (patient, next) => {
    if (mutation.current || !statuses.includes(next)) return;
    mutation.current = true; setSavingId(patient.id);
    try {
      await FrontendAPI.updatePatient(patient.id, { status: next, expectedVersion: patient.version });
      if (active.current) { addToast('Patient status saved.', 'success'); reload(); }
    } catch (cause) { if (active.current) addToast(cause.message || 'Status could not be saved. The recorded status is unchanged.', 'error'); }
    finally { mutation.current = false; if (active.current) setSavingId(null); }
  };

  return <div className="mx-auto max-w-[1600px] space-y-6">
    <header className="flex flex-wrap items-start justify-between gap-4"><div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300"><Users size={15} aria-hidden="true" />Patient records</p><h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-slate-100">Patient directory</h1><p className={'mt-2 text-sm ' + muted}>Find registered patients and open their clinical records.</p></div><div className="flex flex-wrap gap-2"><button type="button" disabled={waiting || !!savingId} onClick={reload} className={quiet}><RefreshCw size={15} className={waiting ? 'motion-safe:animate-spin' : ''} aria-hidden="true" />Refresh</button><button type="button" onClick={() => setIsNewPatientOpen(true)} className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"><UserPlus size={17} aria-hidden="true" />Add patient</button></div></header>
    <section aria-label="Patient directory" className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 dark:border-slate-700"><div><h2 className="text-sm font-semibold">Browse patient records</h2><p className={'mt-1 text-xs ' + muted}>Alphabetical by name. One page at a time.</p></div><span className={'text-xs ' + muted}>{status === 'All' ? 'Current directory' : status + ' records'}</span></div>
      <div className="border-b border-slate-100 p-4 dark:border-slate-700 sm:px-5"><div className="flex flex-wrap items-end gap-3"><label className="min-w-0 flex-1 basis-72"><span className={'mb-1.5 block text-xs font-medium ' + muted}>Patient name</span><span className="relative block"><Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden="true" /><input type="search" aria-label="Search patient name prefix" placeholder="Type the beginning of a patient's name..." value={search} onChange={event => { setSearch(event.target.value); reset(); }} className={input + ' w-full pl-10 pr-10'} />{search && <button type="button" aria-label="Clear patient search" onClick={() => { setSearch(''); reset(); }} className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1.5 text-slate-400"><X size={15} aria-hidden="true" /></button>}</span></label>
        <label><span className={'mb-1.5 block text-xs font-medium ' + muted}>Status</span><select aria-label="Patient status" value={status} onChange={event => { setStatus(event.target.value); reset(); }} className={input}><option value="All">Current directory</option><option>Active</option><option>Critical</option><option>Inactive</option></select></label>
        <label><span className={'mb-1.5 block text-xs font-medium ' + muted}>Gender</span><select aria-label="Patient gender" value={gender} onChange={event => { setGender(event.target.value); reset(); }} className={input}><option value="All">All genders</option><option>Male</option><option>Female</option><option>Other</option></select></label>
        <label><span className={'mb-1.5 block text-xs font-medium ' + muted}>Page size</span><select aria-label="Patients per page" value={pageSize} onChange={event => { setPageSize(Number(event.target.value)); reset(); }} className={input}>{[20, 50, 100].map(size => <option key={size} value={size}>{size} per page</option>)}</select></label>
      </div><div className="mt-2 flex flex-wrap items-center justify-between gap-2"><p className={'text-[11px] ' + muted}>Name search includes later pages. Current directory excludes inactive records.</p>{filtered && <button type="button" onClick={clear} className="min-h-8 text-xs font-semibold text-blue-600 dark:text-blue-300">Clear filters</button>}</div></div>
      {currentError ? <div role="alert" className="m-5 rounded-xl border border-slate-200 p-5 dark:border-slate-600"><h3 className="text-sm font-semibold">Directory unavailable</h3><p className={'mt-2 text-xs ' + muted}>{currentError.message}</p><button type="button" onClick={reload} className={quiet + ' mt-4'}>Reload directory</button></div> : waiting ? <><p role="status" className={'flex items-center justify-center gap-2 py-16 text-sm ' + muted}><LoaderCircle size={20} className="motion-safe:animate-spin" aria-hidden="true" />Loading patient records...</p><LoadingRows /></> : !patients.length ? <div className="px-5 py-12 text-center"><Users size={28} className="mx-auto mb-3 text-slate-400" aria-hidden="true" /><h3 className="text-sm font-semibold">{filtered ? 'No matching patients' : 'No patient records yet'}</h3><p className={'mx-auto mt-2 max-w-sm text-xs leading-relaxed ' + muted}>{filtered ? 'Try the beginning of a full name or adjust the filters.' : 'Add a patient to begin building your directory.'}</p>{filtered && <button type="button" onClick={clear} className={quiet + ' mt-4'}>Reset directory filters</button>}</div> : <>
        <div className="hidden max-h-[60vh] overflow-auto xl:block"><table className="w-full min-w-[900px] table-fixed text-left"><caption className="sr-only">Registered patients in alphabetical order</caption><thead className="sticky top-0 z-10 border-b border-slate-100 bg-white dark:border-slate-700 dark:bg-slate-800"><tr className={'text-xs ' + muted}>{[['Patient', '27%'], ['Contact', '19%'], ['Age / gender', '15%'], ['Last visit', '13%'], ['Status', '12%'], ['Record', '14%']].map(([label, width]) => <th key={label} scope="col" style={{ width }} className="px-4 py-3 font-medium">{label}</th>)}</tr></thead><tbody className="divide-y divide-slate-100 dark:divide-slate-700">{patients.map(patient => <tr key={patient.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-700/20"><td className="px-4 py-4"><Identity patient={patient} /></td><td className="px-4 py-4"><Contact patient={patient} /></td><td className="px-4 py-4"><Demographics patient={patient} /></td><td className={'px-4 py-4 text-sm ' + muted}>{patientVisit(patient.lastVisit)}</td><td className="px-4 py-4"><Status patient={patient} disabled={!!savingId} saving={savingId === patient.id} onChange={changeStatus} /></td><td className="px-3 py-4"><RecordAction patient={patient} onOpen={setSelected} /></td></tr>)}</tbody></table></div>
        <ul aria-label="Patient cards" className="max-h-[60vh] overflow-y-auto divide-y divide-slate-100 dark:divide-slate-700 xl:hidden">{patients.map(patient => <li key={patient.id} className="p-4 sm:px-5"><Identity patient={patient} /><div className="mt-4 grid min-w-0 grid-cols-2 gap-4"><div><p className={'mb-2 text-[10px] ' + muted}>Contact</p><Contact patient={patient} /></div><div><p className={'mb-2 text-[10px] ' + muted}>Age / gender</p><Demographics patient={patient} /></div></div><p className={'mt-3 text-xs ' + muted}>Last visit: {patientVisit(patient.lastVisit)}</p><div className="mt-4 flex flex-wrap items-center justify-between gap-2"><Status patient={patient} disabled={!!savingId} saving={savingId === patient.id} onChange={changeStatus} /><RecordAction patient={patient} onOpen={setSelected} /></div></li>)}</ul>
      </>}
      {!waiting && !currentError && <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-3 dark:border-slate-700"><p role="status" className={'text-xs ' + muted}>Page {cursors.length} · {patients.length} {patients.length === 1 ? 'patient' : 'patients'} shown</p><div className="flex gap-2"><button type="button" aria-label="Previous patient page" disabled={cursors.length === 1 || !!savingId} onClick={() => setCursors(values => values.slice(0, -1))} className={quiet}><ChevronLeft size={15} aria-hidden="true" />Previous</button><button type="button" aria-label="Next patient page" disabled={!page?.hasMore || !!savingId} onClick={() => setCursors(values => [...values, page.nextCursor])} className={quiet}>Next<ChevronRight size={15} aria-hidden="true" /></button></div></footer>}
    </section>
    <NewPatientModal isOpen={isNewPatientOpen} onClose={() => setIsNewPatientOpen(false)} onPatientCreated={reload} />
    {selected && <MedicalRecordDrawer key={selected.id} isOpen onClose={() => setSelected(null)} patient={selected} onStartConsultation={startConsultation} />}
    {typeof linkedId === 'string' && linkedId && <LinkedPatientRecord key={location.key} patientId={linkedId} onStartConsultation={startConsultation}
      onClose={() => navigate({ pathname: location.pathname, search: location.search, hash: location.hash }, { replace: true, state: null })} />}
  </div>;
}
export default function PatientRecord() {
  const { currentUser } = useAuth();
  return <Directory key={currentUser?.uid} />;
}
