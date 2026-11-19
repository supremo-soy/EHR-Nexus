import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { FlaskConical, ScanText, Upload, Search, LoaderCircle, ChevronDown } from 'lucide-react';
import { FrontendAPI } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../components/ui/ToastProvider';
import LabDetailsModal from '../components/labs/LabDetailsModal';
import SmartLabParserModal from '../components/labs/SmartLabParserModal';
import LaboratoryQueue from '../components/labs/LaboratoryQueue';
import { labQueueKey } from '../utils/labQueuePresentation';
import { patientName } from '../utils/patientDirectory';
import DocumentNotification from '../components/labs/DocumentNotification';
import UploadSecurityQueue from '../components/labs/UploadSecurityQueue';
import PhotoQualityWarning from '../components/labs/PhotoQualityWarning';
import { checkPhotoQuality } from '../utils/photoQuality';

const muted = 'text-slate-500 dark:text-slate-400';
const input = 'min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm focus:outline-hidden focus:ring-2 focus:ring-blue-500/30 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-900';

function LaboratoryContent() {
  const navigate = useNavigate();
  const { userRole } = useAuth();
  const { addToast } = useToast();
  const [labs, setLabs] = useState(null), [loading, setLoading] = useState(true), [error, setError] = useState(null);
  const [patients, setPatients] = useState([]), [patientSearch, setPatientSearch] = useState(''), [patientPage, setPatientPage] = useState({ rows: [], next: null });
  const [patientLoading, setPatientLoading] = useState(true), [patientError, setPatientError] = useState(''), [patientCursor, setPatientCursor] = useState(null), [patientRetry, setPatientRetry] = useState(0);
  const [patientId, setPatientId] = useState(''), [selectedLab, setSelectedLab] = useState(null), [parserOpen, setParserOpen] = useState(false);
  const [reviewIntent, setReviewIntent] = useState('document');
  const [reviewSession,setReviewSession]=useState(0);
  const [uploading, setUploading] = useState(false), [uploadMessage, setUploadMessage] = useState(''), [dragging, setDragging] = useState(false);
  const active = useRef(false), generation = useRef(0), pending = useRef(false), uploadLock = useRef(false), picker = useRef(null);
  const lastRead = useRef(0);
  const load = useCallback(async () => {
    if (pending.current) return;
    pending.current = true; lastRead.current = Date.now(); const request = ++generation.current;
    try {
      const rows = await FrontendAPI.getLaboratoryResults();
      if (!Array.isArray(rows)) throw new Error('Report queue could not be confirmed.');
      if (active.current && request === generation.current) { setLabs(rows); setError(null); }
    } catch (cause) { if (active.current && request === generation.current) setError(cause); }
    finally { pending.current = false; if (active.current && request === generation.current) setLoading(false); }
  }, []);
  // StrictMode replays this effect while the shared initial read is pending.
  // Keep that request valid; the account-keyed component and active flag guard real unmounts.
  useEffect(() => { active.current = true; load(); return () => { active.current = false; }; }, [load]);
  const reload = () => { if (!pending.current) { setLoading(true); setError(null); load(); } };
  useEffect(() => {
    if (selectedLab || parserOpen || !labs?.some(row => ['queued', 'reading'].includes(row.processingState))) return;
    const timer = setInterval(() => { if (document.visibilityState === 'visible') load(); }, 15000);
    return () => clearInterval(timer);
  }, [labs, selectedLab, parserOpen, load]);
  useEffect(() => {
    const refresh = () => { if (document.visibilityState === 'visible' && !selectedLab && !parserOpen && Date.now()-lastRead.current>5000) load(); };
    window.addEventListener('focus', refresh);
    return () => window.removeEventListener('focus', refresh);
  }, [selectedLab, parserOpen, load]);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(async () => {
      setPatientLoading(true); setPatientError('');
      try {
        const response = await FrontendAPI.getPatients({ paginate: true, pageSize: 20, search: patientSearch.trim(), ...(patientCursor ? { startAfter: patientCursor } : {}) });
        if (!Array.isArray(response?.patients) || typeof response.hasMore !== 'boolean' || response.hasMore && (!response.patients.length || typeof response.nextCursor !== 'string' || !response.nextCursor || response.nextCursor === patientCursor)) throw new Error('Patient choices could not be confirmed.');
        if (current) {
          setPatientPage(previous => ({ rows: patientCursor ? [...previous.rows, ...response.patients.filter(row => !previous.rows.some(item => item.id === row.id))] : response.patients, next: response.hasMore ? response.nextCursor : null }));
          setPatients(previous => [...previous, ...response.patients.filter(row => !previous.some(item => item.id === row.id))]);
        }
      } catch (cause) { if (current) setPatientError(cause.message || 'Patient choices could not be loaded.'); }
      finally { if (current) setPatientLoading(false); }
    }, patientSearch.trim() ? 300 : 0);
    return () => { current = false; clearTimeout(timer); };
  }, [patientSearch, patientCursor, patientRetry]);
  const upsert = row => {
    if (!active.current || !row?.id) return;
    generation.current++; setLoading(false);
    setLabs(previous => [row, ...(previous || []).filter(item => labQueueKey(item) !== labQueueKey(row))]);
  };
  const selectedPatient = patients.find(patient => patient.id === patientId);
  const choices = selectedPatient && !patientPage.rows.some(row => row.id === patientId) ? [selectedPatient, ...patientPage.rows] : patientPage.rows;
  const [qualityHold, setQualityHold] = useState(null);
  const processFiles = async (files, qualityChecked = false) => {
    if (uploadLock.current || !files?.length) return;
    if (!selectedPatient) { setUploadMessage('Choose a patient before uploading a report.'); return; }
    const targetId = patientId, test = 'General Lab Test';
    uploadLock.current = true; setUploading(true); setQualityHold(null);
    if (!qualityChecked) {
      // Pause before uploading when a photo looks too poor to read automatically.
      setUploadMessage('Checking photo quality...');
      const list = Array.from(files);
      const results = await Promise.all(list.map(file => checkPhotoQuality(file)));
      const flagged = list.map((file, index) => ({ name: file.name, problems: results[index]?.problems || [] })).filter(item => item.problems.length);
      if (flagged.length) {
        uploadLock.current = false;
        if (active.current) { setUploading(false); setUploadMessage(''); setQualityHold({ files: list, flagged }); }
        return;
      }
    }
    setUploadMessage('Uploading reports...');
    let saved = 0, failed = 0;
    for (const file of Array.from(files)) {
      if (!active.current) break;
      try {
        if (!/\.(pdf|png|jpe?g|jfif|webp|bmp)$/i.test(file.name) || file.size > 15 * 1024 * 1024) throw new Error('Choose a PDF or supported image up to 15 MB.');
        const attachment = await FrontendAPI.uploadFile(file);
        if (!active.current) break;
        if (!attachment?.url || !attachment.filename) throw new Error('Document upload could not be confirmed.');
        const response = userRole==='Doctor'
          ? await FrontendAPI.uploadLabResult({ patientId: targetId, test, type: /\.pdf$/i.test(file.name) ? 'pdf' : 'image', documentCategory: 'laboratory', fileUrl: attachment.url, filename: attachment.filename })
          : await FrontendAPI.submitPatientDocument({patientId:targetId,fileUrl:attachment.url,filename:attachment.filename,documentCategory:'laboratory'});
        if (!response?.lab?.id) throw new Error('Report save could not be confirmed. Refresh the queue before retrying.');
        upsert(response.lab); saved++;
      } catch (cause) { failed++; if (active.current) addToast(cause.message || 'Report could not be uploaded.', 'error'); }
    }
    uploadLock.current = false;
    if (active.current) {
      setUploading(false);
      setUploadMessage(`${saved} report${saved === 1 ? '' : 's'} submitted for automatic reading${failed ? `; ${failed} could not be submitted` : ''}.`);
    }
  };
  return <div className="mx-auto max-w-[1600px] space-y-6">
    <DocumentNotification onOpen={row=>{upsert(row);setReviewIntent('document');setReviewSession(value=>value+1);setSelectedLab(row);}}/>
    <header><p className="mb-2 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-widest text-slate-500 dark:text-slate-400"><FlaskConical size={15} aria-hidden="true" />Diagnostics</p><h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-slate-100">{userRole==='Doctor'?'Documents & results':'Laboratory reports'}</h1><p className={'mt-2 text-sm ' + muted}>{userRole==='Doctor'?'Review patient documents, then verify selected lab results when needed.':'Manage uploaded reports and review results before clinical verification.'}</p></header>
    {userRole !== 'Doctor' && <details open aria-label="Add laboratory report" className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800 sm:p-5">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-sm font-semibold [&::-webkit-details-marker]:hidden"><span className="flex items-center gap-2"><Upload size={17} className="text-blue-600" aria-hidden="true"/>{userRole === 'Doctor' ? 'Read a lab report' : 'Upload a lab report'}</span><ChevronDown size={16} aria-hidden="true"/></summary>
      <div className="mt-4 grid items-end gap-3 sm:grid-cols-2"><label><span className={'mb-1.5 block text-xs font-medium ' + muted}>Find patient by name</span><span className="relative block"><Search size={15} aria-hidden="true" className="absolute left-3 top-3.5 text-slate-400" /><input aria-label="Find upload patient" type="search" value={patientSearch} disabled={uploading} onChange={event => { setPatientSearch(event.target.value); setPatientCursor(null); setPatientPage({ rows: [], next: null }); setPatientLoading(true); }} placeholder="Type the beginning of a patient's name..." className={input + ' pl-9'} /></span></label><label><span className={'mb-1.5 block text-xs font-medium ' + muted}>Patient for this report</span><select aria-label="Patient for document uploads" value={patientId} disabled={uploading} onChange={event => setPatientId(event.target.value)} className={input}><option value="">Choose a patient</option>{choices.map(patient => <option key={patient.id} value={patient.id}>{patientName(patient)}</option>)}</select></label></div>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2"><p className={'text-[11px] ' + muted}>{selectedPatient ? 'Report recipient: ' + patientName(selectedPatient) : 'Select a patient to enable document reading.'}</p>{patientLoading ? <p role="status" className={'flex items-center gap-1 text-[11px] ' + muted}><LoaderCircle size={12} className="motion-safe:animate-spin" aria-hidden="true" />Loading patient choices...</p> : patientPage.next ? <button type="button" disabled={uploading} onClick={() => { setPatientLoading(true); setPatientCursor(patientPage.next); }} className="min-h-8 text-xs font-semibold text-blue-600 dark:text-blue-300">More patient choices</button> : patientSearch && !patientPage.rows.length && <p className={'text-xs ' + muted}>No patients match this name.</p>}</div>
      {patientError && <div role="alert" className="mt-3 rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-600">Patient choices are unavailable. <button type="button" disabled={patientLoading} onClick={() => setPatientRetry(value => value + 1)} className="font-semibold underline">Retry patient choices</button></div>}
      <div className="mt-4 space-y-3 border-t border-slate-100 pt-3 dark:border-slate-700">
        {userRole === 'Doctor' ? <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-slate-300 p-4 dark:border-slate-600">
          <div><p className="text-sm font-medium">Read the report with two OCR engines</p><p className={'mt-1 text-xs ' + muted}>PDF or photo, up to 15 MB. Results both engines agree on are confirmed; anything uncertain is listed for you to check.</p></div>
          <button type="button" onClick={() => setParserOpen(true)} disabled={!selectedPatient} className="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40"><ScanText size={16} aria-hidden="true" />Read a report now</button>
        </div> : <div onDragOver={event => { event.preventDefault(); if (!uploading && selectedPatient) setDragging(true); }} onDragLeave={() => setDragging(false)} onDrop={event => { event.preventDefault(); setDragging(false); processFiles(Array.from(event.dataTransfer.files || [])); }} className={'flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed p-4 ' + (dragging ? 'border-blue-500' : 'border-slate-300 dark:border-slate-600')}>
          <div><p className="text-sm font-medium">Upload original files for automatic reading</p><p className={'mt-1 text-xs ' + muted}>PDF, PNG, JPG/JFIF, WebP or BMP &middot; Up to 15 MB per file</p><p className={'mt-1 text-[11px] ' + muted}>Two OCR engines read each report after upload. Results they agree on are verified automatically when the patient name matches; anything uncertain is held for you to check.</p></div>
          <button type="button" disabled={uploading || !selectedPatient} onClick={() => picker.current?.click()} className="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-3 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40">{uploading ? 'Uploading...' : 'Choose files'}</button>
          <input ref={picker} aria-label="Choose original laboratory files" type="file" multiple accept=".pdf,.png,.jpg,.jpeg,.jfif,.webp,.bmp" disabled={uploading || !selectedPatient} className="sr-only" onChange={event => { /* Copy before clearing: clearing the picker empties its live FileList. */ const files = Array.from(event.target.files || []); event.target.value = ''; processFiles(files); }} />
        </div>}
      </div>
      {qualityHold && <div className="mt-3 space-y-3">{qualityHold.flagged.map(item => <PhotoQualityWarning key={item.name} fileName={item.name} problems={item.problems} accepted={false} />)}<div className="flex flex-wrap gap-2"><button type="button" onClick={() => setQualityHold(null)} className="min-h-10 rounded-lg bg-amber-600 px-4 text-sm font-semibold text-white hover:bg-amber-700">Cancel and choose other files</button><button type="button" disabled={uploading} onClick={() => processFiles(qualityHold.files, true)} className="min-h-10 rounded-lg border border-slate-200 px-4 text-sm font-semibold disabled:opacity-50 dark:border-slate-600">Upload {qualityHold.files.length === 1 ? 'it' : `all ${qualityHold.files.length} files`} anyway</button></div></div>}
      {uploadMessage && <p role="status" className={'mt-3 text-xs ' + muted}>{uploadMessage}</p>}
    </details>}
    <LaboratoryQueue onReadReport={userRole==='Doctor' ? () => setParserOpen(true) : undefined} labs={labs} loading={loading} error={error} onReload={reload} doctorView={userRole==='Doctor'} onOpen={(row,intent)=>{setReviewIntent(intent);setSelectedLab(row);}} onChart={id => navigate('/dashboard/patients', userRole === 'Doctor' ? { state: { patientRecordId: id } } : undefined)} />
    <UploadSecurityQueue/>
    <SmartLabParserModal isOpen={parserOpen} onClose={() => setParserOpen(false)} patients={patients.map(patient => ({ ...patient, name: patientName(patient) }))} patientChoices={choices.map(patient => ({ ...patient, name: patientName(patient) }))} patientSearch={patientSearch} onPatientSearch={value => { setPatientSearch(value); setPatientCursor(null); setPatientPage({ rows: [], next: null }); setPatientLoading(true); }} patientId={patientId} onPatientChange={setPatientId} onSaved={row => { upsert(row); addToast(row?.state === 'verified' ? 'Lab results saved and verified.' : 'Report saved.', 'success'); }} />
    <LabDetailsModal documentFirst={userRole==='Doctor'} initialIntent={reviewIntent} isOpen={!!selectedLab} onClose={() => setSelectedLab(null)} key={selectedLab ? labQueueKey(selectedLab)+':'+reviewSession : 'closed'} lab={selectedLab} patients={patients.map(patient => ({ ...patient, name: patientName(patient) }))} onImport={row => { setSelectedLab(null); setPatientId(patients.some(patient => patient.id === row.patientId) ? row.patientId : ''); setParserOpen(true); }} onReviewed={row => { upsert(row); setSelectedLab(row); }} />
  </div>;
}
export default function Laboratory() {
  const { currentUser, userRole } = useAuth();
  return <LaboratoryContent key={currentUser?.uid + ':' + userRole} />;
}
