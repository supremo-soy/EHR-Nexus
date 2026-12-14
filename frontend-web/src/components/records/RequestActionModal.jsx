import { useEffect, useRef, useState } from 'react';
import { useDocumentPreview, PageIndicator, LetterFields } from './LetterPreview';
import Modal from '../ui/Modal';
import { FrontendAPI } from '../../services/api';
import RequestHistory from './RequestHistory';
import SourceRecordPicker from './SourceRecordPicker';
const input = 'mt-2 w-full rounded-xl border border-slate-200 bg-white p-3 text-sm dark:border-slate-700 dark:bg-slate-900';
export default function RequestActionModal({ row, action, onClose, onSaved, onReload }) {
  const [reason, setReason] = useState('');
  const [dueDate, setDueDate] = useState(row.dueDate || '');
  const [sources, setSources] = useState(null);
  const [sourceId, setSourceId] = useState('');
  const [sourcesFailed, setSourcesFailed] = useState(false);
  const [statement, setStatement] = useState('');
  const [referredSpecialty, setReferredSpecialty] = useState('');
  const [referredDoctor, setReferredDoctor] = useState('');
  const referral = row.type === 'Referral Letter';
  const letter = action === 'finalize' && (referral || row.type === 'Medical Certificate');
  const withPreview = letter || (action === 'finalize' && row.type === 'Lab Report');
  const preview = useDocumentPreview(withPreview, row, statement, referredDoctor, referredSpecialty);
  const [file, setFile] = useState(null);
  const [doctors, setDoctors] = useState([]);
  const [doctorId, setDoctorId] = useState(row.assignedDoctorId || '');
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [conflict, setConflict] = useState(false);
  const lock = useRef(false);
  const uploaded = useRef(null);
  const clinical = row.type !== 'Medical Records', lab = row.type === 'Lab Report';
  useEffect(() => {
    let active = true;
    if (['prepare', 'generate'].includes(action) && clinical) FrontendAPI.getDoctors().then(result => { if (active) setDoctors(result); }).catch(cause => { if (active) setError(cause.message || 'Doctors could not load. Close this form and try again.'); });
    if (action === 'generate') FrontendAPI.getRequestSources(row.id).then(result => {
      if (!active) return;
      const rows = Array.isArray(result?.sources) ? result.sources : [];
      setSources(rows);
      // The record the patient named is selected for the front desk to confirm.
      const requested = rows.find(item => item.requested);
      if (requested) { setSourceId(requested.id); setDoctorId(requested.doctorId || ''); }
    }).catch(cause => { if (active) { setSources([]); setSourcesFailed(true); setError(cause.message || 'Finalized records could not load. Close and retry.'); } });
    return () => { active = false; };
  }, [action, clinical, row.id]);
  const submit = async event => {
    event.preventDefault(); if (lock.current || conflict || (withPreview && (!preview.ready || !confirmed))) return;
    if (action === 'generate' && !sourceId) { setError('Choose the record to generate the draft from.'); return; }
    lock.current = true; setBusy(true); setError('');
    try {
      const data = { action, expectedRevision: row.revision || 0, reason, ...(action === 'prepare' && clinical ? { doctorId } : {}), ...(action === 'approve' ? { signedAcknowledged: confirmed } : {}) };
      if (file) {
        uploaded.current ||= await FrontendAPI.uploadFile(file);
        if (!uploaded.current.url) throw new Error('Upload could not be confirmed. Reload before continuing.');
        Object.assign(data, { fileUrl: uploaded.current.url, fileName: file.name });
      }
      let result;
      if (action === 'generate') { const source = (sources || []).find(item => item.id === sourceId); result = await FrontendAPI.generateRequestDraft(row.id, { expectedRevision: row.revision || 0, sourceType: source?.type, sourceId, ...(clinical ? { doctorId } : {}) }); }
      else if (action === 'finalize') result = await FrontendAPI.finalizeRequestDraft(row.id, { expectedRevision: row.revision || 0, statement, signedAcknowledged: confirmed, ...preview.signing, ...(referral ? { referredSpecialty, referredDoctor } : {}) });
      else result = await FrontendAPI.requestAction(row.id, { ...data, ...(action === 'due' ? { dueDate } : {}) });
      if (result?.request?.id !== row.id) throw new Error('The change could not be confirmed. Reload this request.');
      onSaved(result.request);
    } catch (cause) {
      setError(cause.message || 'The change could not be confirmed.');
      setConflict(!cause.status || [401, 403, 404, 408, 409].includes(cause.status) || cause.status >= 500);
    } finally { lock.current = false; setBusy(false); }
  };
  const title = { prepare: clinical ? 'Send document for doctor review' : 'Prepare record copy', approve: 'Review and approve signed document', decline: 'Decline document request', return: 'Return for changes', reopen: 'Reopen for a new reviewer', recover: 'Recover unavailable document', history: 'Request status history', due: 'Change target date', generate: 'Generate draft from records', finalize: 'Review and sign generated draft' }[action];
  return <Modal isOpen title={title} onClose={() => { if (!lock.current) onClose(); }} width={withPreview ? "max-w-2xl" : "max-w-lg"}>
    <form className="space-y-4 p-6" onSubmit={submit} onChange={event => {
      if (withPreview && event.target.type !== 'checkbox') setConfirmed(false);
    }}>
      <div><p className="font-semibold">{row.patient}</p><p className="text-sm text-slate-500">{row.type} · {row.reason || 'No reason provided'}</p></div>
      <RequestHistory row={row} />
      {withPreview && <PageIndicator preview={preview} />}
      {error && <div role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}{conflict && <button type="button" className="mt-2 block font-semibold underline" onClick={onReload}>Reload request</button>}</div>}
      {action !== 'history' && <fieldset disabled={busy || conflict} className="space-y-4">
        {action === 'recover' && <p className="text-sm text-slate-600 dark:text-slate-300">Use this only if the prepared file is missing, changed or blocked. Preparation restarts and any previous approval is retained in the internal audit record. A replacement document requires fresh approval before release.</p>}
        {action === 'reopen' && <p className="text-sm text-slate-600 dark:text-slate-300">Use this when the assigned doctor's account is inactive or unavailable. This reopens preparation; attach a new document and select an active reviewing doctor before approval. Existing approval cannot be reused.</p>}
        {action === 'due' && <label className="block text-sm font-semibold">Target date<input aria-label="Target date" required type="date" value={dueDate} onChange={event => setDueDate(event.target.value)} className={input} /><span className="text-xs font-normal text-slate-500">New requests start with a three-weekday target. Weekends are excluded; adjust dates for clinic holidays.</span></label>}
        {action === 'generate' && <>
          <fieldset className="space-y-2"><legend className="text-sm font-semibold">Source record</legend>
            {row.requestedSource && Array.isArray(sources) && <p className="text-xs text-slate-500">{sources.some(item => item.requested) ? 'The patient chose a record. It is listed first and selected; confirm it before generating.' : 'The record the patient chose is no longer available (it may have been replaced). Choose the right record below, or check with the patient.'}</p>}
            <SourceRecordPicker rows={sources} loading={sources === null} error={sourcesFailed ? 'Records could not load. Close this form and try again.' : ''} value={sourceId} requestedLabel="Chosen by patient"
              onChange={id => { setSourceId(id); setDoctorId((sources || []).find(item => item.id === id)?.doctorId || ''); }}
              onOpen={item => Promise.resolve().then(() => FrontendAPI.viewDocument(item.fileUrl)).catch(cause => setError(cause.message || 'The original document could not open.'))}
              emptyText="No eligible records yet. Finalize the consultation or verify the lab report first; you can also use a manually prepared document." />
          </fieldset>
          <p className="text-xs leading-5 text-slate-500">Drafts reproduce recorded findings; certificate wording, fitness decisions, referral instructions and dates require doctor review.</p>
          {clinical && <label className="block text-sm font-semibold">{lab ? 'Reviewing doctor' : 'Source consultation doctor'}<select aria-label="Reviewing doctor" required value={doctorId} onChange={event => setDoctorId(event.target.value)} className={input}><option value="">{lab ? 'Choose the doctor who will sign' : 'Choose the source consultation doctor'}</option>{doctors.map(doctor => <option key={doctor.id} value={doctor.id}>{doctor.name}</option>)}</select></label>}
        </>}
        {action === 'finalize' && <>
          <button type="button" className="font-semibold text-teal-600" onClick={() => FrontendAPI.viewDocument(row.draftFileUrl)}>Open draft for clinical review</button>
          {lab && <p className="text-sm text-slate-600 dark:text-slate-300">Verified results are read-only. You can add remarks below. Each issued page includes your signature.</p>}
          {letter && <LetterFields preview={preview} referral={referral} input={input} />}
          {referral && <><label className="block text-sm font-semibold">Referred specialty<input aria-label="Referred specialty" required maxLength={120} value={referredSpecialty} onChange={event => setReferredSpecialty(event.target.value)} className={input} placeholder="e.g. Pediatrics" /></label><label className="block text-sm font-semibold">Referred doctor <span className="font-normal text-slate-500">(optional)</span><input aria-label="Referred doctor" maxLength={150} value={referredDoctor} onChange={event => setReferredDoctor(event.target.value)} className={input} placeholder="e.g. Dr. Maria Santos" /></label></>}<label className="block text-sm font-semibold">{referral || lab ? <>Remarks <span className="font-normal text-slate-500">(optional)</span></> : 'Recommendation'}<textarea aria-label={referral || lab ? 'Remarks' : 'Recommendation'} required={!referral && !lab} rows={referral ? 3 : 6} maxLength={6000} value={statement} onChange={event => setStatement(event.target.value)} className={input} placeholder="Enter the certification or referral wording, dates and instructions you have clinically confirmed." /></label>
          <label className="flex gap-2 text-sm"><input aria-label="Confirm generated signature" disabled={withPreview && !preview.ready} required type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} />I have reviewed the draft and the source record, I confirm this statement, and I authorize the use of my saved signature on the final PDF.</label>
        </>}
        {['prepare', 'approve'].includes(action) && <>
          {(row.draftFileUrl || row.finalFileUrl) && <button type="button" className="font-semibold text-teal-600" onClick={() => FrontendAPI.viewDocument(row.finalFileUrl || row.draftFileUrl)}>Open document for review</button>}
          <label className="block text-sm font-semibold">{action === 'approve' ? 'Signed final PDF' : 'Document file'}<input aria-label="Document file" required type="file" accept={action === 'approve' ? '.pdf' : '.pdf,.png,.jpg,.jpeg,.docx'} className={input} onChange={event => { const next = event.target.files[0]; if (next?.size > 10 * 1024 * 1024) { setError('File exceeds the 10 MB limit.'); setFile(null); return; } setError(''); setFile(next); uploaded.current = null; }} /></label>
          {action === 'prepare' && clinical && <label className="block text-sm font-semibold">Reviewing doctor<select aria-label="Reviewing doctor" required value={doctorId} onChange={event => setDoctorId(event.target.value)} className={input}><option value="">Choose a doctor</option>{doctors.map(doctor => <option key={doctor.id} value={doctor.id}>{doctor.name}</option>)}</select></label>}
          {action === 'approve' && <><p className="text-xs leading-5 text-slate-500">Upload the final PDF you have signed. Your saved profile signature and license are recorded with this approval; the system does not stamp or alter the uploaded PDF.</p><label className="flex gap-2 text-sm"><input aria-label="Confirm signed document" required type="checkbox" checked={confirmed} onChange={event => setConfirmed(event.target.checked)} />I have reviewed and signed this final document, exactly as shown, and I approve it for release.</label></>}
        </>}
        {!['generate', 'finalize'].includes(action) && <label className="block text-sm font-semibold">{action === 'due' ? 'Reason for changing target date' : action === 'decline' ? 'Decline reason' : action === 'return' ? 'Changes required' : ['reopen', 'recover'].includes(action) ? 'Reason for reopening' : 'Review note (optional)'}<textarea aria-label="Action reason" required={['decline', 'return', 'due', 'reopen', 'recover'].includes(action)} maxLength={3000} rows={3} value={reason} onChange={event => setReason(event.target.value)} className={input} /><span className="text-xs font-normal text-slate-500">This reason appears in the request's status history, including the patient portal.</span></label>}
      </fieldset>}
      <div className="flex justify-end gap-3 border-t border-slate-100 pt-4"><button type="button" disabled={busy} onClick={onClose} className="rounded-xl border px-4 py-2 text-sm font-semibold">Close</button>{action !== 'history' && <button type="submit" disabled={busy || conflict || (withPreview && !preview.ready) || (['prepare', 'approve'].includes(action) && !file) || (['approve', 'finalize'].includes(action) && !confirmed) || (action === 'generate' && !sourceId)} className="rounded-xl bg-teal-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50">{busy ? 'Saving…' : 'Confirm'}</button>}</div>
    </form>
  </Modal>;
}
