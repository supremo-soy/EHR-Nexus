import { medicalRecordNumber } from '../../utils/recordPresentation';
import { useEffect, useRef, useState } from 'react';
import { FileText, ScanText, Upload, Loader2, Check, CircleCheck, CircleAlert, Pencil, X, RotateCcw } from 'lucide-react';
import Modal from '../ui/Modal';
import PdfPreview from '../ui/PdfPreview';
import { FrontendAPI } from '../../services/api';
import { documentType } from '../../utils/ocrTextLayout';
import { checkPhotoQuality } from '../../utils/photoQuality';
import PhotoQualityWarning from './PhotoQualityWarning';
import AiNotice from '../ui/AiNotice';
import { MAX_BATCH_FILES, moveItem } from '../../utils/documentBatch';
import { inAndroidApp } from '../../utils/appShell';

/*
 * Lab reader: the document goes to the server's two-engine reader (Tesseract and
 * RapidOCR must agree). Agreed rows arrive confirmed; rows the reader held back are
 * listed with what each engine saw, for the doctor to choose, type or skip.
 */
const input = 'w-full min-h-9 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-sm text-slate-800 outline-hidden focus:ring-2 focus:ring-blue-500/30 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100';
// Reading uses two OCR engines on the clinic server; long or unclear reports can take several minutes.
// Check every 2.5 s for the first 2 minutes, then every 5 s (fewer reads), for up to 10 minutes.
const POLL_MS = 2500, SLOW_POLL_MS = 5000, SLOW_AFTER_MS = 2 * 60 * 1000, POLL_LIMIT_MS = 10 * 60 * 1000;
const READING_STATES = ['queued', 'reading', 'not-started'];
const shown = value => (value === null || value === undefined || value === '' ? '' : String(value));
const asValue = text => (/^-?\d+(\.\d+)?$/.test(text.trim()) ? Number(text.trim()) : text.trim());
const flagStyle = { high: 'bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300', low: 'bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300' };

// The report once the server has finished reading it; null when the reader was closed meanwhile.
async function untilRead(lab, stillOpen) {
  const started = Date.now();
  let latest = lab;
  while (READING_STATES.includes(latest.processingState || 'queued') && latest.state !== 'verified') {
    if (Date.now() - started > POLL_LIMIT_MS) throw new Error('Reading is taking longer than usual. The report stays in the Laboratory queue and will update when reading finishes.');
    await new Promise(resolve => setTimeout(resolve, Date.now() - started > SLOW_AFTER_MS ? SLOW_POLL_MS : POLL_MS));
    if (!stillOpen()) return null;
    latest = (await FrontendAPI.getLabResult(lab.id))?.lab || latest;
  }
  return latest;
}

export default function SmartLabParserModal(props) {
  return props.isOpen ? <ReaderSession {...props} /> : null;
}

function ReaderSession({ onClose, patients, patientId, onPatientChange, onSaved, patientChoices, patientSearch, onPatientSearch }) {
  const [file, setFile] = useState(null), [preview, setPreview] = useState(null), [zoom, setZoom] = useState(0);
  const [step, setStep] = useState('choose'), [status, setStatus] = useState(''), [error, setError] = useState('');
  const [lab, setLab] = useState(null), [edits, setEdits] = useState({}), [editing, setEditing] = useState(null);
  const [held, setHeld] = useState([]), [confirmed, setConfirmed] = useState(false), [share, setShare] = useState(false);
  const [photoProblems, setPhotoProblems] = useState([]);
  const [waiting, setWaiting] = useState(null), [queue, setQueue] = useState([]), [position, setPosition] = useState(0), [notUploaded, setNotUploaded] = useState([]);
  const picker = useRef(null), alive = useRef(true), previewUrl = useRef(null), run = useRef(0);
  useEffect(() => () => { alive.current = false; run.current++; if (previewUrl.current) URL.revokeObjectURL(previewUrl.current); }, []);
  const selected = patients.find(p => p.id === patientId);
  const automatic = lab?.state === 'verified' && lab?.verificationMethod === 'automatic';
  const rows = (lab?.biomarkers || []).map((row, index) => ({ ...row, ...(edits[index] || {}), index, edited: Boolean(edits[index]) }));
  const agreed = row => automatic || row.method === 'two-reading-agreement';
  const included = held.filter(item => item.include);
  const incomplete = included.some(item => !item.name.trim() || !String(item.value).trim());
  const busy = ['uploading', 'reading', 'saving'].includes(step);

  // Files chosen together: one report per file, or the pages of one report joined in order.
  const choose = chosen => {
    if (busy) return;
    const files = Array.from(chosen || []);
    if (!files.length) return;
    setError('');
    if (!selected) { setError('Choose the patient for this report first.'); return; }
    try {
      files.forEach(item => { if (!['pdf', 'image'].includes(documentType(item))) throw new Error('Choose a PDF or an image of the report.'); });
    } catch (failure) { setError(failure.message); return; }
    if (files.some(item => item.size > 15 * 1024 * 1024)) { setError('Document exceeds the 15 MB limit.'); return; }
    if (files.length > MAX_BATCH_FILES) { setError(`Choose up to ${MAX_BATCH_FILES} files at once.`); return; }
    if (files.length === 1) { start([files]); return; }
    setWaiting(files);
  };
  const show = chosen => {
    if (previewUrl.current) URL.revokeObjectURL(previewUrl.current);
    previewUrl.current = URL.createObjectURL(chosen);
    setFile(chosen); setPreview(previewUrl.current); setZoom(0);
  };
  const clearResult = () => { setLab(null); setPhotoProblems([]); setEdits({}); setEditing(null); setHeld([]); setConfirmed(false); setShare(false); };
  // Shows one report of the queue and waits until the server has read it.
  const openReport = async (reports, index, id) => {
    const current = () => alive.current && run.current === id;
    const report = reports[index];
    setPosition(index); setError(''); clearResult(); show(report.files[0]);
    // Advisory only: a poor photo is still read, and held rows show what could not be confirmed.
    Promise.all(report.files.map(item => checkPhotoQuality(item).catch(() => null))).then(results => {
      if (current()) setPhotoProblems([...new Map(results.flatMap(result => result?.problems || []).map(item => [item.code, item])).values()]);
    });
    try {
      setStep('reading'); setStatus('Reading with two OCR engines and comparing their results... This can take a few minutes for multi-page or unclear reports.');
      if (report.joined) FrontendAPI.getUploadPreview(report.joined).then(blob => { if (current()) show(new File([blob], `${report.files.length} pages.pdf`, { type: 'application/pdf' })); }).catch(() => {});
      const latest = await untilRead(report.lab, current);
      if (!latest || !current()) return;
      if (latest.processingState === 'failed') throw new Error(latest.processingMessage || 'The document could not be read. Try a clearer photo or the PDF.');
      setLab(latest);
      setHeld((latest.automaticVerification?.heldBack || []).map(item => {
        const first = item.readings?.[0] || {};
        return { ...item, include: false, value: '', unit: shown(first.unit), referenceRange: shown(first.referenceRange) };
      }));
      setStep('review'); setStatus('');
    } catch (failure) {
      if (current()) { setError(failure.message || 'The document could not be read.'); setStep(reports.length > 1 ? 'failed' : 'choose'); }
    }
  };
  // reports: one list of files for each report. Each is uploaded and queued for reading, then they open one by one.
  const start = async reports => {
    const id = ++run.current;
    const current = () => alive.current && run.current === id;
    setWaiting(null); setQueue([]); setPosition(0); clearResult(); show(reports[0][0]);
    const created = [], failures = [];
    for (const [index, files] of reports.entries()) {
      const prefix = reports.length > 1 ? `Report ${index + 1} of ${reports.length}. ` : '';
      try {
        setStep('uploading'); setStatus(`${prefix}Uploading and running the security check...`);
        const uploads = [];
        for (const item of files) {
          const attachment = await FrontendAPI.uploadFile(item);
          if (!current()) return;
          if (!attachment?.url || !attachment.filename) throw new Error('The upload could not be confirmed.');
          uploads.push(attachment);
        }
        if (uploads.length > 1) setStatus(`${prefix}Joining ${uploads.length} pages into one report...`);
        const attachment = uploads.length > 1 ? await FrontendAPI.joinUploadedPages(uploads.map(item => item.filename)) : uploads[0];
        if (!current()) return;
        const response = await FrontendAPI.uploadLabResult({ patientId, test: 'General Lab Test', type: uploads.length > 1 || documentType(files[0]) === 'pdf' ? 'pdf' : 'image',
          documentCategory: 'laboratory', fileUrl: attachment.url, filename: attachment.filename });
        if (!response?.lab?.id) throw new Error('The report could not be created. Check the Laboratory queue before retrying.');
        created.push({ lab: response.lab, files, joined: uploads.length > 1 ? attachment.filename : null });
        if (reports.length > 1 && current()) onSaved(response.lab);
      } catch (failure) {
        if (!current()) return;
        failures.push({ name: files[0].name, message: failure.message || 'The document could not be read.' });
      }
    }
    if (!current()) return;
    if (!created.length) { setError(reports.length > 1 ? failures.map(item => `${item.name}: ${item.message}`).join(' ') : failures[0].message); setStep('choose'); return; }
    setQueue(created);
    setNotUploaded(failures);
    await openReport(created, 0, id);
  };
  const last = position >= queue.length - 1;
  const next = () => openReport(queue, position + 1, run.current);

  const changeHeld = (index, changes) => setHeld(previous => previous.map((item, i) => (i === index ? { ...item, ...changes } : item)));
  const save = async () => {
    if (!lab || busy || incomplete || (!automatic && !confirmed)) return;
    setStep('saving'); setError('');
    try {
      let current = lab;
      if (automatic) {
        for (const row of rows.filter(r => r.edited)) {
          current = (await FrontendAPI.correctLabResult(current.id, { expectedRevision: current.revision || 0, index: row.index, value: asValue(String(row.value)),
            unit: row.unit || null, referenceRange: row.referenceRange || null, reason: 'Corrected against the original report in the lab reader' })).lab;
        }
        for (const item of included) {
          current = (await FrontendAPI.correctLabResult(current.id, { expectedRevision: current.revision || 0, name: item.name.trim(), value: asValue(item.value),
            unit: item.unit.trim() || null, referenceRange: item.referenceRange.trim() || null, reason: 'Added from the original report (held back by the automatic reader)' })).lab;
        }
        if (share && !current.doctorSeenAt) current = (await FrontendAPI.shareLabWithPatient(current.id, { expectedRevision: current.revision || 0 })).lab;
      } else {
        const biomarkers = [...rows.map(({ name, value, unit, referenceRange, status, sourceText, source, method }) => ({ name, value: typeof value === 'number' ? value : asValue(String(value)),
          unit: unit || null, referenceRange: referenceRange || null, status: status || 'uninterpreted', sourceText: sourceText || null, source: source || null, ...(method ? { method } : {}) })),
        ...included.map(item => ({ name: item.name.trim(), value: asValue(item.value), unit: item.unit.trim() || null, referenceRange: item.referenceRange.trim() || null,
          status: 'uninterpreted', sourceText: item.sourceText || null, source: 'Entered by doctor from the original report' }))];
        current = (await FrontendAPI.reviewLabResult(current.id, { expectedRevision: current.revision || 0, biomarkers, state: 'verified', sourceCompared: true })).lab;
      }
      if (!current?.id) throw new Error('The save could not be confirmed. Check the report in the Laboratory queue.');
      onSaved(current);
      if (last) onClose(); else next();
    } catch (failure) { setError(failure.message || 'Could not save. Your entries are kept.'); setStep('review'); }
  };
  const restart = () => { run.current++; setWaiting(null); setQueue([]); setNotUploaded([]); setPosition(0); setPhotoProblems([]); setFile(null); setPreview(null); setLab(null); setHeld([]); setEdits({}); setEditing(null); setError(''); setStep('choose'); };

  return <Modal isOpen onClose={step === 'saving' ? () => {} : onClose} title="Lab report reader" width="max-w-7xl" panelClassName="lg:h-[90dvh] lg:max-h-[90dvh]" bodyClassName="min-h-0 lg:overflow-hidden">
    <div className="flex flex-col lg:h-full">
      <div className="flex shrink-0 flex-wrap items-end justify-between gap-3 border-b border-slate-200 bg-slate-50/70 px-4 py-3 dark:border-slate-700 dark:bg-slate-900/30 sm:px-6">
        {onPatientSearch && !lab && <label className="min-w-0 flex-1 text-xs font-medium text-slate-500 lg:max-w-xs">Find patient by name
          <input type="search" aria-label="Find patient by name" className={`${input} mt-1`} value={patientSearch || ''} disabled={busy} onChange={e => onPatientSearch(e.target.value)} placeholder="Type a patient's name..." />
        </label>}
        <label className="min-w-0 flex-1 text-xs font-medium text-slate-500 lg:max-w-sm">Patient for this report
          <select aria-label="Assign to patient" className={`${input} mt-1 font-semibold`} value={patientId} disabled={busy || Boolean(lab)} onChange={e => onPatientChange(e.target.value)}>
            <option value="">Choose a patient</option>
            {(patientChoices ? [...(selected && !patientChoices.some(p => p.id === selected.id) ? [selected] : []), ...patientChoices] : patients).map(p => <option key={p.id} value={p.id}>{p.name || `${p.firstName || ''} ${p.lastName || ''}`.trim()}{medicalRecordNumber(p) ? ` / MRN: ${medicalRecordNumber(p)}` : ''}</option>)}
          </select>
        </label>
        <ol className="flex items-center gap-2 text-xs text-slate-400" aria-label="Reading steps">
          {[['Upload', ['uploading', 'reading', 'review', 'saving']], ['Read', ['reading', 'review', 'saving']], ['Check', ['review', 'saving']], ['Save', ['saving']]].map(([label, active], i) =>
            <li key={label} className={`flex items-center gap-1.5 ${active.includes(step) ? 'font-semibold text-blue-600 dark:text-blue-300' : ''}`}>{i > 0 && <span className="text-slate-300">/</span>}{label}</li>)}
        </ol>
      </div>
      <input ref={picker} type="file" multiple={!inAndroidApp()} aria-label="Choose lab document" accept=".pdf,.png,.jpg,.jpeg,.jfif,.webp,.bmp" className="sr-only" disabled={busy}
        onChange={e => { const chosen = Array.from(e.target.files || []); e.target.value = ''; choose(chosen); }} />
      {photoProblems.length > 0 && <div className="mx-4 mt-3 shrink-0"><PhotoQualityWarning problems={photoProblems} fileName={file?.name} /></div>}
      {notUploaded.length > 0 && <p role="alert" className="mx-4 mt-3 shrink-0 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/30 dark:text-red-200">Not uploaded: {notUploaded.map(item => `${item.name} (${item.message})`).join('; ')}</p>}
      {error && <p role="alert" className="mx-4 mt-3 shrink-0 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/30 dark:text-red-200">{error}</p>}
      <div className="grid min-h-0 flex-1 gap-5 p-4 sm:p-5 lg:grid-cols-[1.1fr_1fr]">
        <section aria-label="Original report" className="flex min-h-0 min-w-0 flex-col rounded-xl border border-slate-200 bg-slate-50/60 dark:border-slate-700 dark:bg-slate-900/30">
          <div className="flex shrink-0 items-center justify-between gap-2 border-b border-slate-200 px-3 py-2 dark:border-slate-700">
            <h3 className="flex min-w-0 items-center gap-2 text-sm font-semibold"><FileText size={16} className="shrink-0 text-blue-600" /><span className="truncate" title={file?.name}>{file?.name || 'Original report'}</span></h3>
            <div className="flex shrink-0 items-center gap-2">
              {preview && documentType(file) === 'image' && <select aria-label="Document zoom" className="rounded-md border border-slate-200 bg-white px-2 py-1.5 text-xs dark:border-slate-600 dark:bg-slate-800" value={zoom} onChange={e => setZoom(Number(e.target.value))}>
                <option value={0}>Fit page</option><option value={1}>Fit width</option><option value={1.5}>150%</option><option value={2}>200%</option><option value={3}>300%</option></select>}
              {file && !busy && <button type="button" onClick={restart} className="inline-flex min-h-8 items-center gap-1.5 rounded-md px-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"><RotateCcw size={13} />Read another</button>}
            </div>
          </div>
          <div className="min-h-0 flex-1 p-2" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (!busy && !lab) choose(e.dataTransfer.files); }}>
            {preview ? (documentType(file) === 'image'
              ? <div className="h-[420px] overflow-auto rounded-lg bg-white lg:h-full dark:bg-slate-950"><img src={preview} alt="Original lab report" className={zoom === 0 ? 'mx-auto h-full w-full object-contain p-2' : 'mx-auto object-contain'} style={zoom === 0 ? undefined : { width: `${zoom * 100}%`, maxWidth: 'none' }} /></div>
              : <PdfPreview title="Original PDF lab report" src={preview} className="h-[420px] w-full rounded-lg lg:h-full" />)
              : <button type="button" disabled={busy || !selected} onClick={() => picker.current?.click()} className="flex h-[320px] w-full flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed border-slate-300 text-center hover:border-blue-400 hover:bg-blue-50/40 disabled:cursor-not-allowed disabled:opacity-60 lg:h-full dark:border-slate-600 dark:hover:bg-slate-800">
                  <Upload size={30} className="text-blue-500" />
                  <span className="text-sm font-semibold">{selected ? 'Choose or drop one or more lab reports' : 'Choose the patient first'}</span>
                  <span className="max-w-xs text-xs text-slate-500">PDF or photo, up to 15 MB each, {MAX_BATCH_FILES} at once. Two OCR engines read them; results they agree on are marked ready for you to verify.</span>
                </button>}
          </div>
        </section>

        <section aria-label="Results" className="flex min-h-0 min-w-0 flex-col">
          {(step === 'uploading' || step === 'reading') && <div role="status" className="flex flex-1 flex-col items-center justify-center gap-4 rounded-xl border border-slate-200 p-8 text-center dark:border-slate-700">
            <Loader2 size={32} className="animate-spin text-blue-600" />
            <p className="text-sm font-semibold">{status}</p>
            <p className="max-w-xs text-xs text-slate-500">This usually takes 20 to 60 seconds. You can close this window; the report keeps reading in the Laboratory queue.</p>
          </div>}
          {waiting && step === 'choose' && <section aria-label="Files chosen together" className="flex flex-1 flex-col gap-3 rounded-xl border border-slate-200 p-4 dark:border-slate-700">
            <h4 className="text-sm font-semibold">{waiting.length} files chosen. What are they?</h4>
            <ol className="divide-y divide-slate-100 rounded-lg border border-slate-200 dark:divide-slate-700 dark:border-slate-700">{waiting.map((item, index) => <li key={item.name + index} className="flex items-center gap-2 px-3 py-2 text-sm">
              <span className="w-6 text-xs text-slate-500">{index + 1}.</span><span className="min-w-0 flex-1 truncate" title={item.name}>{item.name}</span>
              <button type="button" aria-label={`Move ${item.name} up`} disabled={index === 0} onClick={() => setWaiting(rows => moveItem(rows, index, -1))} className="rounded-md border border-slate-200 px-2 py-1 text-xs disabled:opacity-40 dark:border-slate-600">Up</button>
              <button type="button" aria-label={`Move ${item.name} down`} disabled={index === waiting.length - 1} onClick={() => setWaiting(rows => moveItem(rows, index, 1))} className="rounded-md border border-slate-200 px-2 py-1 text-xs disabled:opacity-40 dark:border-slate-600">Down</button>
            </li>)}</ol>
            <div className="grid gap-2 sm:grid-cols-2">
              <button type="button" onClick={() => start(waiting.map(item => [item]))} className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm font-semibold hover:border-blue-400 dark:border-slate-600">{waiting.length} separate reports</button>
              <button type="button" onClick={() => start([waiting])} className="min-h-11 rounded-lg border border-slate-300 px-3 text-sm font-semibold hover:border-blue-400 dark:border-slate-600">Pages of one report, in this order</button>
            </div>
            <button type="button" onClick={() => setWaiting(null)} className="self-start text-xs text-slate-500 underline">Choose other files</button>
          </section>}
          {step === 'failed' && <div className="flex flex-1 flex-col items-center justify-center gap-3 rounded-xl border border-slate-200 p-8 text-center dark:border-slate-700">
            <CircleAlert size={28} className="text-slate-500" /><p className="text-sm font-semibold">Report {position + 1} of {queue.length} could not be read here.</p>
            <p className="max-w-xs text-xs text-slate-500">The original stays in the Laboratory queue.</p>
            <button type="button" onClick={last ? onClose : next} className="min-h-10 rounded-lg bg-blue-600 px-4 text-xs font-semibold text-white">{last ? 'Close' : 'Next report'}</button>
          </div>}
          {!waiting && step === 'choose' && <div className="flex flex-1 flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-slate-200 p-8 text-center dark:border-slate-700">
            <ScanText size={28} className="text-blue-500" />
            <h4 className="text-sm font-semibold">Results will appear here</h4>
            <p className="max-w-xs text-xs leading-6 text-slate-500">Confirmed results are marked with a check. Anything the reader was unsure about is listed separately for you to check against the original.</p>
          </div>}
          {lab && (step === 'review' || step === 'saving') && <>
            <AiNotice kind="ocr" className="mb-3 shrink-0" />
            {queue.length > 1 && <div className="mb-3 flex shrink-0 items-center justify-between gap-2 rounded-xl bg-slate-50 px-3 py-2 text-sm dark:bg-slate-900/40"><span className="font-semibold">Report {position + 1} of {queue.length}</span>{!last && <button type="button" disabled={busy} onClick={next} className="text-xs font-semibold text-blue-600 underline disabled:opacity-50 dark:text-blue-300">Skip for now, next report</button>}</div>}
            <div className="shrink-0 rounded-xl border border-slate-200 p-3 dark:border-slate-700">
              <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm">
                <span className="flex items-center gap-1.5 font-semibold text-teal-700 dark:text-teal-300"><CircleCheck size={16} />{rows.filter(agreed).length} confirmed by both readers</span>
                {held.length > 0 && <span className="flex items-center gap-1.5 font-semibold text-slate-700 dark:text-slate-300"><CircleAlert size={16} />{held.length} to check</span>}
              </div>
              <p className="mt-1 text-xs text-slate-500">{automatic
                ? 'Verified automatically: the patient name matched and both readers agreed. Add any held results below.'
                : lab.automaticVerification?.status === 'ready' ? 'Ready to verify: both readings agreed and the patient name matched. Check the results against the original, then save to verify them.'
                : lab.automaticVerification?.reason ? `Needs a closer look: ${lab.automaticVerification.reason}` : 'Check the results against the original, then save to verify them.'}</p>
            </div>
            <div className="mt-3 min-h-0 flex-1 space-y-4 overflow-y-auto pr-1">
              {held.length > 0 && <div>
                <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-700 dark:text-slate-300">To check against the original</h4>
                <ul className="space-y-2">{held.map((item, index) => <li key={index} className="rounded-xl border border-slate-200 bg-slate-50/50 p-3 dark:border-slate-900 dark:bg-slate-950/20">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0"><p className="text-sm font-semibold">{item.name}</p><p className="text-[11px] text-slate-500">{item.reason}</p></div>
                    <label className="flex shrink-0 items-center gap-1.5 text-xs font-medium"><input type="checkbox" checked={item.include} disabled={busy} onChange={e => changeHeld(index, { include: e.target.checked })} />Add result</label>
                  </div>
                  {item.readings?.length > 0 && <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs"><span className="text-slate-500">Readers saw:</span>
                    {item.readings.map((option, i) => <button key={i} type="button" disabled={busy} onClick={() => changeHeld(index, { include: true, value: shown(option.value), unit: shown(option.unit) || item.unit, referenceRange: shown(option.referenceRange) || item.referenceRange })}
                      className={`rounded-md border px-2 py-1 font-semibold tabular-nums ${item.include && item.value === shown(option.value) ? 'border-blue-500 bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-200' : 'border-slate-200 bg-white hover:border-blue-400 dark:border-slate-600 dark:bg-slate-800'}`}>{shown(option.value)}</button>)}</div>}
                  {item.include && <div className="mt-2 grid grid-cols-3 gap-2">
                    <label className="text-[11px] font-semibold">Result<input aria-label={`Result for ${item.name}`} className={`${input} mt-1`} value={item.value} disabled={busy} onChange={e => changeHeld(index, { value: e.target.value })} /></label>
                    <label className="text-[11px] font-semibold">Unit<input aria-label={`Unit for ${item.name}`} className={`${input} mt-1`} value={item.unit} disabled={busy} onChange={e => changeHeld(index, { unit: e.target.value })} /></label>
                    <label className="text-[11px] font-semibold">Reference<input aria-label={`Reference for ${item.name}`} className={`${input} mt-1`} value={item.referenceRange} disabled={busy} onChange={e => changeHeld(index, { referenceRange: e.target.value })} /></label>
                  </div>}
                  {item.sourceText && <p className="mt-2 truncate font-mono text-[11px] text-slate-500" title={item.sourceText}>Read as: {item.sourceText}</p>}
                </li>)}</ul>
              </div>}
              <div>
                <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Results</h4>
                {!rows.length && <p className="rounded-xl border border-dashed border-slate-200 p-4 text-center text-xs text-slate-500 dark:border-slate-700">No results could be confirmed. Add the held results above, or try a clearer photo or the PDF.</p>}
                <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white dark:divide-slate-700 dark:border-slate-700 dark:bg-slate-800">
                  {rows.map(row => <li key={row.index} className="px-3 py-2.5">
                    {editing === row.index
                      ? <div className="grid grid-cols-[1fr_1fr_1fr_auto] items-end gap-2">
                          <label className="text-[11px] font-semibold">{row.name}<input aria-label={`Edit result ${row.name}`} className={`${input} mt-1`} defaultValue={shown(row.value)} id={`edit-value-${row.index}`} /></label>
                          <label className="text-[11px] font-semibold">Unit<input aria-label={`Edit unit ${row.name}`} className={`${input} mt-1`} defaultValue={shown(row.unit)} id={`edit-unit-${row.index}`} /></label>
                          <label className="text-[11px] font-semibold">Reference<input aria-label={`Edit reference ${row.name}`} className={`${input} mt-1`} defaultValue={shown(row.referenceRange)} id={`edit-range-${row.index}`} /></label>
                          <div className="flex gap-1">
                            <button type="button" aria-label="Keep edit" className="rounded-md bg-blue-600 p-2 text-white" onClick={() => {
                              const get = key => document.getElementById(`edit-${key}-${row.index}`)?.value ?? '';
                              const original = lab.biomarkers[row.index];
                              const next = { value: get('value').trim(), unit: get('unit').trim() || null, referenceRange: get('range').trim() || null };
                              const same = shown(original.value) === next.value && (original.unit || null) === next.unit && (original.referenceRange || null) === next.referenceRange;
                              setEdits(previous => { const copy = { ...previous }; if (same || !next.value) delete copy[row.index]; else copy[row.index] = next; return copy; });
                              setEditing(null);
                            }}><Check size={14} /></button>
                            <button type="button" aria-label="Cancel edit" className="rounded-md border border-slate-200 p-2 dark:border-slate-600" onClick={() => setEditing(null)}><X size={14} /></button>
                          </div>
                        </div>
                      : <div className="flex items-center gap-3">
                          {agreed(row) && !row.edited ? <CircleCheck size={16} className="shrink-0 text-teal-600" aria-label="Confirmed by both readers" /> : <Pencil size={14} className="shrink-0 text-slate-600" aria-label={row.edited ? 'Edited' : 'Check against the original'} />}
                          <span className="min-w-0 flex-1 truncate text-sm font-medium" title={row.name}>{row.name}</span>
                          <span className="text-sm font-semibold tabular-nums">{shown(row.value)} <span className="text-xs font-normal text-slate-500">{row.unit || ''}</span></span>
                          {(row.status === 'high' || row.status === 'low') && <span className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${flagStyle[row.status]}`}>{row.status}</span>}
                          <span className="hidden w-24 text-right text-[11px] text-slate-500 sm:block">{row.referenceRange || ''}</span>
                          <button type="button" aria-label={`Edit ${row.name}`} disabled={busy} onClick={() => setEditing(row.index)} className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-700"><Pencil size={13} /></button>
                        </div>}
                  </li>)}
                </ul>
              </div>
            </div>
            <div className="mt-3 shrink-0 space-y-2 border-t border-slate-200 pt-3 dark:border-slate-700">
              {automatic
                ? <label className="flex items-center gap-2 text-xs"><input type="checkbox" checked={share} disabled={busy || Boolean(lab.doctorSeenAt)} onChange={e => setShare(e.target.checked)} />{lab.doctorSeenAt ? 'Already shared with the patient' : 'Also share these results with the patient'}</label>
                : <label className="flex items-start gap-2 text-xs"><input type="checkbox" className="mt-0.5" checked={confirmed} disabled={busy} onChange={e => setConfirmed(e.target.checked)} /><span>I compared the patient and these results with the original report.<span className="block text-[11px] text-slate-500">Saving verifies the results and makes them available to the patient.</span></span></label>}
              {incomplete && <p className="text-xs text-slate-700 dark:text-slate-300">Enter a result for each held row you are adding, or untick it.</p>}
              <div className="flex justify-end gap-2">
                <button type="button" disabled={busy} onClick={onClose} className="min-h-10 rounded-lg px-3 text-xs font-semibold text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-700">Close</button>
                <button type="button" disabled={busy || incomplete || (!automatic && !confirmed) || (automatic && !included.length && !rows.some(r => r.edited) && !share)} onClick={save}
                  className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-blue-600 px-4 text-xs font-semibold text-white hover:bg-blue-700 disabled:bg-slate-200 disabled:text-slate-500 dark:disabled:bg-slate-700 dark:disabled:text-slate-400">
                  {step === 'saving' ? <Loader2 size={15} className="animate-spin" /> : <Check size={15} />}
                  {automatic ? 'Save changes' : `Verify ${rows.length + included.length} results`}
                </button>
              </div>
            </div>
          </>}
        </section>
      </div>
    </div>
  </Modal>;
}
