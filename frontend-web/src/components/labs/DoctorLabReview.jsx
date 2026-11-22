import { medicalRecordNumber } from '../../utils/recordPresentation';
import { useCallback, useEffect, useRef, useState } from 'react';
import { CircleCheck, CircleAlert, Pencil, Check, X, Loader2, RefreshCw, ChevronDown, FileText, ExternalLink } from 'lucide-react';
import Modal from '../ui/Modal';
import PdfPreview from '../ui/PdfPreview';
import { FrontendAPI } from '../../services/api';
import { doctorReportWork } from '../../utils/labQueuePresentation';
import { recordDay } from '../../utils/patientDiagnoses';
import { displayAppointmentDate } from '../../utils/appointmentPresentation';
import AiNotice from '../ui/AiNotice';

/*
 * Doctor review of a laboratory report: the original and the results side by side,
 * results both OCR engines agreed on marked confirmed, held rows offered with what each
 * reader saw, and one action to verify (and share) or to save changes.
 */
const input = 'w-full min-h-9 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-sm text-slate-800 outline-hidden focus:ring-2 focus:ring-blue-500/30 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100';
const quiet = 'inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-slate-200 px-3 text-xs font-semibold hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:hover:bg-slate-700';
const shown = value => (value === null || value === undefined ? '' : typeof value === 'object' ? Object.entries(value).map(([k, v]) => `${k}: ${v}`).join(' · ') : String(value));
const asValue = text => (/^-?\d+(\.\d+)?$/.test(String(text).trim()) ? Number(String(text).trim()) : String(text).trim());
const flagStyle = { high: 'bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300', low: 'bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-300' };
const REREAD_STATES = ['failed', 'not-started', 'partially-extracted', 'extracted'];
const heldRows = snapshot => (snapshot.state === 'verified' && snapshot.verificationMethod !== 'automatic' ? [] : (snapshot.automaticVerification?.heldBack || []))
  .map(item => { const first = item.readings?.[0] || {}; return { ...item, include: false, value: '', unit: shown(first.unit), referenceRange: shown(first.referenceRange) }; });

export default function DoctorLabReview({ onClose, lab, onReviewed, patients = [], addToast = () => {} }) {
  const [snapshot, setSnapshot] = useState(lab);
  const [edits, setEdits] = useState({}), [editing, setEditing] = useState(null), [held, setHeld] = useState(() => heldRows(lab));
  const [confirmed, setConfirmed] = useState(false), [share, setShare] = useState(false), [patientId, setPatientId] = useState(lab.patientId || '');
  const [busy, setBusy] = useState(''), [error, setError] = useState(''), [preview, setPreview] = useState(null), [previewType, setPreviewType] = useState('');
  const [zoom, setZoom] = useState(0), [copyReason, setCopyReason] = useState('');
  const alive = useRef(true), previewUrl = useRef(null);
  const filename = snapshot.filename || String(snapshot.fileUrl || '').split('/').pop();
  const verified = snapshot.state === 'verified';
  const automatic = verified && snapshot.verificationMethod === 'automatic';
  const reading = ['queued', 'reading'].includes(snapshot.processingState);
  const closed = Boolean(snapshot.replacedBy) || snapshot.documentReviewState === 'replacement-requested';
  const multiPatient = Boolean(snapshot.sourceIdentityReview?.multiplePatients);
  const work = doctorReportWork(snapshot);
  const rows = (snapshot.biomarkers || []).map((row, index) => ({ ...row, ...(edits[index] || {}), index, edited: Boolean(edits[index]) }));
  const agreed = row => automatic || row.method === 'two-reading-agreement';
  const included = held.filter(item => item.include);
  const incomplete = included.some(item => !String(item.value).trim());
  const editable = !closed && !reading && (!verified || automatic);
  const changed = included.length > 0 || rows.some(row => row.edited);

  const apply = useCallback(updated => {
    if (!alive.current || !updated) return;
    setSnapshot(updated); setEdits({}); setEditing(null); setHeld(heldRows(updated)); setConfirmed(false); setShare(false);
    onReviewed?.(updated);
  }, [onReviewed]);

  useEffect(() => {
    alive.current = true;
    if (filename) {
      FrontendAPI.getUploadPreview(filename).then(blob => {
        if (!alive.current) return;
        previewUrl.current = URL.createObjectURL(blob); setPreview(previewUrl.current); setPreviewType(blob.type);
      }).catch(() => { if (alive.current) setPreview(''); });
    }
    return () => { alive.current = false; if (previewUrl.current) URL.revokeObjectURL(previewUrl.current); };
  }, [filename]);

  useEffect(() => {
    if (!reading) return undefined;
    const timer = setInterval(async () => {
      try { const response = await FrontendAPI.getLabResult(snapshot.id); if (response?.lab && !['queued', 'reading'].includes(response.lab.processingState)) apply(response.lab); }
      catch { /* keep polling; the queue still shows progress */ }
    }, 3000);
    return () => clearInterval(timer);
  }, [reading, snapshot.id, apply]);

  const run = async (kind, action, message) => {
    setBusy(kind); setError('');
    try { const updated = await action(); apply(updated); if (message) addToast(message, 'success'); return updated; }
    catch (failure) { setError(failure.status === 409 ? 'This report changed since you opened it. Reload it, then try again.' : failure.message || 'The change could not be saved.'); return null; }
    finally { if (alive.current) setBusy(''); }
  };
  const heldBiomarker = item => ({ name: item.name, value: asValue(item.value), unit: item.unit.trim() || null, referenceRange: item.referenceRange.trim() || null,
    status: 'uninterpreted', sourceText: item.sourceText || null, source: 'Entered by doctor from the original report' });
  const verify = () => run('verify', async () => (await FrontendAPI.reviewLabResult(snapshot.id, {
    expectedRevision: snapshot.revision ?? 0, state: 'verified', sourceCompared: true, ...(!snapshot.patientId ? { patientId } : {}),
    biomarkers: [...rows.map(({ name, value, unit, referenceRange, status, sourceText, source, method }) => ({ name, value: typeof value === 'number' ? value : asValue(value),
      unit: unit || null, referenceRange: referenceRange ?? null, status: status || 'uninterpreted', ...(sourceText ? { sourceText } : {}), ...(source ? { source } : {}), ...(method ? { method } : {}) })),
    ...included.map(heldBiomarker)] })).lab, 'Results verified and shared with the patient.');
  const saveChanges = () => run('save', async () => {
    let current = snapshot;
    for (const row of rows.filter(r => r.edited)) {
      current = (await FrontendAPI.correctLabResult(current.id, { expectedRevision: current.revision ?? 0, index: row.index, value: asValue(row.value),
        unit: row.unit || null, referenceRange: row.referenceRange || null, reason: 'Corrected against the original report' })).lab;
    }
    for (const item of included) {
      const { name, value, unit, referenceRange } = heldBiomarker(item);
      current = (await FrontendAPI.correctLabResult(current.id, { expectedRevision: current.revision ?? 0, name, value, unit, referenceRange,
        reason: 'Added from the original report (held back by the automatic reader)' })).lab;
    }
    if (share && !current.doctorSeenAt) current = (await FrontendAPI.shareLabWithPatient(current.id, { expectedRevision: current.revision ?? 0 })).lab;
    return current;
  }, 'Changes saved.');
  const shareNow = () => run('share', async () => (await FrontendAPI.shareLabWithPatient(snapshot.id, { expectedRevision: snapshot.revision ?? 0 })).lab, 'Results shared with the patient.');
  const reread = () => run('reread', async () => (await FrontendAPI.retryDocumentReading(snapshot.id, { expectedRevision: snapshot.revision ?? 0 })).lab, 'Reading again with both OCR engines.');
  const requestCopy = () => run('copy', async () => (await FrontendAPI.reviewLabDocument(snapshot.id, { expectedRevision: snapshot.revision ?? 0, action: 'replacement-requested', reason: copyReason.trim() })).lab, 'The patient was asked for a clearer copy.');
  const reload = () => run('reload', async () => (await FrontendAPI.getLabResult(snapshot.id)).lab);
  const changeHeld = (index, changes) => setHeld(previous => previous.map((item, i) => (i === index ? { ...item, ...changes } : item)));

  const status = snapshot.replacedBy ? 'Replaced by a newer upload' : snapshot.documentReviewState === 'replacement-requested' ? 'Clearer copy requested'
    : reading ? 'Reading...' : automatic ? (snapshot.doctorSeenAt ? 'Verified automatically · shared' : 'Verified automatically · not shared yet')
    : verified ? 'Verified' : 'Needs your check';
  const statusTone = verified ? 'border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200'
    : closed ? 'border-slate-200 text-slate-600 dark:border-slate-600 dark:text-slate-300' : 'border-slate-200 bg-slate-50 text-slate-800 dark:border-slate-900 dark:bg-slate-950/40 dark:text-slate-200';
  const date = snapshot.reportedAt || snapshot.date;
  const canVerify = !verified && !closed && !reading && !multiPatient && (snapshot.patientId || patientId) && !incomplete && confirmed;

  return <Modal isOpen onClose={busy ? () => {} : onClose} title={snapshot.test || 'Lab report'} width="max-w-7xl" panelClassName="lg:h-[90dvh] lg:max-h-[90dvh]" bodyClassName="min-h-0 lg:overflow-hidden">
    <div className="flex flex-col lg:h-full">
      <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-slate-50/70 px-4 py-3 dark:border-slate-700 dark:bg-slate-900/30 sm:px-6">
        <p className="text-sm"><span className="font-semibold">{snapshot.patientId ? snapshot.patient || 'Assigned patient' : 'Patient not assigned'}</span>
          <span className="text-slate-500"> · {work.source}{date ? ` · ${displayAppointmentDate(recordDay(date))}` : ''}</span></p>
        <span className={`rounded-full border px-3 py-1 text-xs font-semibold ${statusTone}`}>{status}</span>
      </div>
      <AiNotice kind="ocr" className="mx-4 mt-3 shrink-0" />
      {error && <p role="alert" className="mx-4 mt-3 shrink-0 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800 dark:border-red-900 dark:bg-red-950/30 dark:text-red-200">{error} <button type="button" className="ml-1 font-semibold underline" onClick={reload}>Reload report</button></p>}
      {multiPatient && <p role="alert" className="mx-4 mt-3 shrink-0 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-900 dark:border-rose-900 dark:bg-rose-950/30 dark:text-rose-100">This document shows more than one patient name. Ask for separate reports before verifying.</p>}
      <div className="grid min-h-0 flex-1 gap-5 p-4 sm:p-5 lg:grid-cols-[1.1fr_1fr]">
        <section aria-label="Original report" className="flex min-h-0 min-w-0 flex-col rounded-xl border border-slate-200 bg-slate-50/60 dark:border-slate-700 dark:bg-slate-900/30">
          <div className="flex shrink-0 items-center justify-between gap-2 border-b border-slate-200 px-3 py-2 dark:border-slate-700">
            <h3 className="flex items-center gap-2 text-sm font-semibold"><FileText size={16} className="text-blue-600" />Original report</h3>
            <div className="flex items-center gap-2">
              {preview && previewType.startsWith('image/') && <select aria-label="Document zoom" className="rounded-md border border-slate-200 bg-white px-2 py-1.5 text-xs dark:border-slate-600 dark:bg-slate-800" value={zoom} onChange={e => setZoom(Number(e.target.value))}>
                <option value={0}>Fit page</option><option value={1}>Fit width</option><option value={1.5}>150%</option><option value={2}>200%</option><option value={3}>300%</option></select>}
              {snapshot.fileUrl && <button type="button" className="inline-flex min-h-8 items-center gap-1 rounded-md px-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800" onClick={() => FrontendAPI.viewDocument(snapshot.fileUrl).catch(failure => setError(failure.message))}><ExternalLink size={13} />Open in new tab</button>}
            </div>
          </div>
          <div className="min-h-0 flex-1 p-2">
            {preview === null ? <div className="flex h-[420px] items-center justify-center text-xs text-slate-500 lg:h-full"><Loader2 size={18} className="mr-2 animate-spin" />Loading the original...</div>
              : !preview ? <div className="flex h-[200px] items-center justify-center text-center text-xs text-slate-500 lg:h-full">The original cannot be shown here. Use “Open in new tab”.</div>
              : previewType === 'application/pdf' ? <PdfPreview title="Original PDF lab report" src={preview} className="h-[420px] w-full rounded-lg lg:h-full" />
              : <div className="h-[420px] overflow-auto rounded-lg bg-white lg:h-full dark:bg-slate-950"><img src={preview} alt="Original lab report" className={zoom === 0 ? 'mx-auto h-full w-full object-contain p-2' : 'mx-auto object-contain'} style={zoom === 0 ? undefined : { width: `${zoom * 100}%`, maxWidth: 'none' }} /></div>}
          </div>
        </section>

        <section aria-label="Results" className="flex min-h-0 min-w-0 flex-col">
          {reading ? <div role="status" className="flex flex-1 flex-col items-center justify-center gap-3 rounded-xl border border-slate-200 p-8 text-center dark:border-slate-700">
              <Loader2 size={30} className="animate-spin text-blue-600" /><p className="text-sm font-semibold">Reading with two OCR engines...</p>
              <p className="max-w-xs text-xs text-slate-500">Results appear here automatically, usually within a minute.</p></div>
            : <>
            <div className="shrink-0 rounded-xl border border-slate-200 p-3 dark:border-slate-700">
              <div className="flex flex-wrap items-center gap-x-5 gap-y-1 text-sm">
                <span className="flex items-center gap-1.5 font-semibold text-teal-700 dark:text-teal-300"><CircleCheck size={16} />{rows.filter(agreed).length} confirmed</span>
                {held.length > 0 && <span className="flex items-center gap-1.5 font-semibold text-slate-700 dark:text-slate-300"><CircleAlert size={16} />{held.length} to check</span>}
                {rows.some(row => !agreed(row)) && <span className="text-xs text-slate-500">{rows.filter(row => !agreed(row)).length} from a single reading</span>}
              </div>
              <p className="mt-1 text-xs text-slate-500">{automatic ? 'Both readers agreed and the patient name matched, so these results were verified automatically.'
                : verified ? 'Verified by a doctor. Verified results are read-only.'
                : snapshot.automaticVerification?.status === 'ready' ? 'Ready to verify: both readings agreed and the patient name matched. Check the values against the original, then verify them.'
                : snapshot.automaticVerification?.reason ? `Needs a closer look: ${snapshot.automaticVerification.reason}` : 'Compare the results with the original, then verify them.'}</p>
            </div>
            <div className="mt-3 min-h-0 flex-1 space-y-4 overflow-y-auto pr-1">
              {editable && held.length > 0 && <div>
                <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-700 dark:text-slate-300">To check against the original</h4>
                <ul className="space-y-2">{held.map((item, index) => <li key={index} className="rounded-xl border border-slate-200 bg-slate-50/50 p-3 dark:border-slate-900 dark:bg-slate-950/20">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0"><p className="text-sm font-semibold">{item.name || 'Unlabelled row'}</p><p className="text-[11px] text-slate-500">{item.reason}</p></div>
                    <label className="flex shrink-0 items-center gap-1.5 text-xs font-medium"><input type="checkbox" checked={item.include} disabled={Boolean(busy)} onChange={e => changeHeld(index, { include: e.target.checked })} />Add result</label>
                  </div>
                  {item.readings?.length > 0 && <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs"><span className="text-slate-500">Readers saw:</span>
                    {item.readings.map((option, i) => <button key={i} type="button" disabled={Boolean(busy)} onClick={() => changeHeld(index, { include: true, value: shown(option.value), unit: shown(option.unit) || item.unit, referenceRange: shown(option.referenceRange) || item.referenceRange })}
                      className={`rounded-md border px-2 py-1 font-semibold tabular-nums ${item.include && item.value === shown(option.value) ? 'border-blue-500 bg-blue-50 text-blue-700 dark:bg-blue-950/40 dark:text-blue-200' : 'border-slate-200 bg-white hover:border-blue-400 dark:border-slate-600 dark:bg-slate-800'}`}>{shown(option.value)}</button>)}</div>}
                  {item.include && <div className="mt-2 grid grid-cols-3 gap-2">
                    <label className="text-[11px] font-semibold">Result<input aria-label={`Result for ${item.name}`} className={`${input} mt-1`} value={item.value} disabled={Boolean(busy)} onChange={e => changeHeld(index, { value: e.target.value })} /></label>
                    <label className="text-[11px] font-semibold">Unit<input aria-label={`Unit for ${item.name}`} className={`${input} mt-1`} value={item.unit} disabled={Boolean(busy)} onChange={e => changeHeld(index, { unit: e.target.value })} /></label>
                    <label className="text-[11px] font-semibold">Reference<input aria-label={`Reference for ${item.name}`} className={`${input} mt-1`} value={item.referenceRange} disabled={Boolean(busy)} onChange={e => changeHeld(index, { referenceRange: e.target.value })} /></label>
                  </div>}
                  {item.sourceText && <p className="mt-2 truncate font-mono text-[11px] text-slate-500" title={item.sourceText}>Read as: {item.sourceText}</p>}
                </li>)}</ul>
              </div>}
              <div>
                <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Results</h4>
                {!rows.length && <p className="rounded-xl border border-dashed border-slate-200 p-4 text-center text-xs text-slate-500 dark:border-slate-700">No results were read from this document.{REREAD_STATES.includes(snapshot.processingState) && !verified && !closed ? ' Try “Read again”, or add the held results above.' : ''}</p>}
                <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white dark:divide-slate-700 dark:border-slate-700 dark:bg-slate-800">
                  {rows.map(row => <li key={row.index} className="px-3 py-2.5">
                    {editing === row.index
                      ? <div className="grid grid-cols-[1fr_1fr_1fr_auto] items-end gap-2">
                          <label className="text-[11px] font-semibold">{row.name}<input aria-label={`Edit result ${row.name}`} className={`${input} mt-1`} defaultValue={shown(row.value)} id={`review-value-${row.index}`} /></label>
                          <label className="text-[11px] font-semibold">Unit<input aria-label={`Edit unit ${row.name}`} className={`${input} mt-1`} defaultValue={shown(row.unit)} id={`review-unit-${row.index}`} /></label>
                          <label className="text-[11px] font-semibold">Reference<input aria-label={`Edit reference ${row.name}`} className={`${input} mt-1`} defaultValue={shown(row.referenceRange)} id={`review-range-${row.index}`} /></label>
                          <div className="flex gap-1">
                            <button type="button" aria-label="Keep edit" className="rounded-md bg-blue-600 p-2 text-white" onClick={() => {
                              const get = key => document.getElementById(`review-${key}-${row.index}`)?.value ?? '';
                              const original = snapshot.biomarkers[row.index];
                              const next = { value: get('value').trim(), unit: get('unit').trim() || null, referenceRange: get('range').trim() || null };
                              const same = shown(original.value) === next.value && (original.unit || null) === next.unit && (shown(original.referenceRange) || null) === next.referenceRange;
                              setEdits(previous => { const copy = { ...previous }; if (same || !next.value) delete copy[row.index]; else copy[row.index] = next; return copy; });
                              setEditing(null); setConfirmed(false);
                            }}><Check size={14} /></button>
                            <button type="button" aria-label="Cancel edit" className="rounded-md border border-slate-200 p-2 dark:border-slate-600" onClick={() => setEditing(null)}><X size={14} /></button>
                          </div>
                        </div>
                      : <div className="flex items-center gap-3">
                          {agreed(row) && !row.edited ? <CircleCheck size={16} className="shrink-0 text-teal-600" aria-label="Confirmed" /> : <Pencil size={14} className="shrink-0 text-slate-600" aria-label={row.edited ? 'Edited' : 'Check against the original'} />}
                          <span className="min-w-0 flex-1 truncate text-sm font-medium" title={row.name}>{row.name}</span>
                          <span className="text-sm font-semibold tabular-nums">{shown(row.value)} <span className="text-xs font-normal text-slate-500">{row.unit || ''}</span></span>
                          {(row.status === 'high' || row.status === 'low') && <span className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${flagStyle[row.status]}`}>{row.status}</span>}
                          <span className="hidden w-24 text-right text-[11px] text-slate-500 sm:block">{shown(row.referenceRange)}</span>
                          {editable && <button type="button" aria-label={`Edit ${row.name}`} disabled={Boolean(busy)} onClick={() => setEditing(row.index)} className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-700"><Pencil size={13} /></button>}
                        </div>}
                  </li>)}
                </ul>
              </div>
              {Array.isArray(snapshot.corrections) && snapshot.corrections.length > 0 && <details className="text-xs"><summary className="cursor-pointer font-semibold">Correction history ({snapshot.corrections.length})</summary>
                <ul className="mt-2 space-y-1">{snapshot.corrections.map((item, index) => <li key={index}><span className="font-semibold">{item.corrected?.name}</span>: {item.action === 'add' ? 'added' : `${shown(item.previous?.value)} changed to`} {shown(item.corrected?.value)} {item.corrected?.unit || ''}. {item.reason}</li>)}</ul></details>}
            </div>
            </>}
          <div className="mt-3 shrink-0 space-y-2 border-t border-slate-200 pt-3 dark:border-slate-700">
            {!verified && !closed && !reading && !snapshot.patientId && <label className="block text-xs font-semibold">Assign to patient
              <select aria-label="Assign report to patient" className={`${input} mt-1`} value={patientId} disabled={Boolean(busy)} onChange={e => setPatientId(e.target.value)}><option value="">Choose a patient</option>
                {patients.map(p => <option key={p.id} value={p.id}>{p.name || `${p.firstName || ''} ${p.lastName || ''}`.trim()}{medicalRecordNumber(p) ? ` · MRN: ${medicalRecordNumber(p)}` : ''}</option>)}</select></label>}
            {!verified && !closed && !reading && <label className="flex items-start gap-2 text-xs"><input type="checkbox" aria-label="Confirm comparison with the original" className="mt-0.5" checked={confirmed} disabled={Boolean(busy) || multiPatient} onChange={e => setConfirmed(e.target.checked)} />
              <span>I compared the patient and these results with the original report.<span className="block text-[11px] text-slate-500">Verifying adds the results to the chart and shares them with the patient.</span></span></label>}
            {automatic && changed && !snapshot.doctorSeenAt && <label className="flex items-center gap-2 text-xs"><input type="checkbox" checked={share} disabled={Boolean(busy)} onChange={e => setShare(e.target.checked)} />Also share the results with the patient</label>}
            {incomplete && <p className="text-xs text-slate-700 dark:text-slate-300">Enter a result for each held row you are adding, or untick it.</p>}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                {!verified && !closed && REREAD_STATES.includes(snapshot.processingState) && <button type="button" className={quiet} disabled={Boolean(busy)} onClick={reread}>{busy === 'reread' ? <Loader2 size={13} className="animate-spin" /> : <RefreshCw size={13} />}Read again</button>}
                {!verified && !closed && <details className="relative"><summary className="flex min-h-9 cursor-pointer list-none items-center gap-1 rounded-lg px-2 text-xs font-semibold text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800">More<ChevronDown size={13} /></summary>
                  <div className="absolute bottom-full left-0 z-10 mb-1 w-72 space-y-2 rounded-lg border border-slate-200 bg-white p-3 shadow-lg dark:border-slate-600 dark:bg-slate-800">
                    <label className="block text-xs font-semibold">Ask the patient for a clearer copy<textarea aria-label="Reason for a clearer copy" maxLength={2000} value={copyReason} disabled={Boolean(busy)} onChange={e => setCopyReason(e.target.value)} placeholder="For example: the photo is blurry; please upload the PDF." className={`${input} mt-1 min-h-16`} /></label>
                    <button type="button" className={quiet} disabled={!copyReason.trim() || Boolean(busy)} onClick={requestCopy}>Send request</button>
                    <p className="text-[11px] text-slate-500">File: {filename || 'not recorded'}</p>
                  </div></details>}
              </div>
              <div className="flex items-center gap-2">
                <button type="button" disabled={Boolean(busy)} onClick={onClose} className="min-h-10 rounded-lg px-3 text-xs font-semibold text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-700">Close</button>
                {automatic && !changed && !snapshot.doctorSeenAt && <button type="button" disabled={Boolean(busy)} onClick={shareNow} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-blue-600 px-4 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50">{busy === 'share' ? <Loader2 size={15} className="animate-spin" /> : <Check size={15} />}Share with patient</button>}
                {automatic && changed && <button type="button" disabled={Boolean(busy) || incomplete} onClick={saveChanges} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-blue-600 px-4 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50">{busy === 'save' ? <Loader2 size={15} className="animate-spin" /> : <Check size={15} />}Save changes</button>}
                {!verified && !closed && !reading && <button type="button" disabled={!canVerify || Boolean(busy)} onClick={verify} className="inline-flex min-h-10 items-center gap-2 rounded-lg bg-blue-600 px-4 text-xs font-semibold text-white hover:bg-blue-700 disabled:bg-slate-200 disabled:text-slate-500 dark:disabled:bg-slate-700 dark:disabled:text-slate-400">{busy === 'verify' ? <Loader2 size={15} className="animate-spin" /> : <Check size={15} />}{rows.length + included.length ? `Verify & share ${rows.length + included.length} results` : 'Mark reviewed'}</button>}
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  </Modal>;
}
