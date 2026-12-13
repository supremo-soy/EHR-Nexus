import { useEffect, useRef, useState } from 'react';
import { FrontendAPI } from '../../services/api';
import Modal from '../ui/Modal';
import { medicalRecordNumber } from '../../utils/recordPresentation';
import { Loader2 } from 'lucide-react';
import SourceRecordPicker from './SourceRecordPicker';

const DOCUMENT_TYPES = ['Medical Certificate', 'Lab Report', 'Referral Letter'];
const input = 'mt-2 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-900';

export default function RecordRequestModal({ staff = false, initialType = 'Medical Certificate', onClose, onCreated }) {
  const [type, setType] = useState(DOCUMENT_TYPES.includes(initialType) ? initialType : 'Medical Certificate');
  const [reason, setReason] = useState('');
  const [patient, setPatient] = useState(null);
  const [search, setSearch] = useState('');
  const [directory, setDirectory] = useState({ patients: [], loading: staff, error: '', retry: 0 });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [unconfirmed, setUnconfirmed] = useState(false);
  const [sourceId, setSourceId] = useState('');
  const [options, setOptions] = useState({ rows: [], loading: false, error: '' });
  const key = useRef(crypto.randomUUID());
  const lock = useRef(false);
  useEffect(() => {
    if (!staff) return;
    let active = true;
    const timer = setTimeout(async () => {
      try {
        const response = await FrontendAPI.getPatients({ search, paginate: true, pageSize: 100 });
        const patients = Array.isArray(response) ? response : response.patients;
        if (!Array.isArray(patients)) throw new Error('The patient directory returned an unreadable response. Please retry.');
        if (active) setDirectory(previous => ({ ...previous, patients, loading: false, error: '' }));
      } catch (cause) {
        if (active) setDirectory(previous => ({ ...previous, loading: false, error: cause.message || 'Patient directory could not load.' }));
      }
    }, 250);
    return () => { active = false; clearTimeout(timer); };
  }, [staff, search, directory.retry]);
  const patientKey = patient?.id || '';
  useEffect(() => {
    // Optional: the records this document can be made from, so the patient can name the exact one.
    setSourceId('');
    if (staff && !patientKey) { setOptions({ rows: [], loading: false, error: '' }); return undefined; }
    let active = true;
    setOptions({ rows: [], loading: true, error: '' });
    (async () => {
      try {
        const result = await FrontendAPI.getRequestSourceOptions(type, staff ? patientKey : undefined);
        if (active) setOptions({ rows: Array.isArray(result?.sources) ? result.sources : [], loading: false, error: '' });
      } catch {
        if (active) setOptions({ rows: [], loading: false, error: 'Your records could not load. You can still submit; describe the record in the reason.' });
      }
    })();
    return () => { active = false; };
  }, [type, staff, patientKey]);
  const submit = async event => {
    event.preventDefault();
    if (lock.current || (staff && !patient)) return;
    lock.current = true; setBusy(true); setError('');
    try {
      const result = await FrontendAPI.createRequest({ type, reason: reason.trim(), idempotencyKey: key.current, ...(staff ? { patientId: patient.id } : {}), ...(sourceId ? { sourceId } : {}) });
      if (!result?.request?.id) throw new Error('The submission could not be confirmed. Retry this same submission.');
      onCreated(result.request);
    } catch (cause) {
      setError(cause.message || 'The document request could not be submitted.');
      setUnconfirmed(!cause.status || cause.status === 408 || cause.status >= 500);
    } finally { lock.current = false; setBusy(false); }
  };
  return <Modal isOpen onClose={() => { if (!lock.current) onClose(); }} title="New document request" width="max-w-lg">
    <form onSubmit={submit} className="space-y-5 p-5 sm:p-6">
      <p className="text-sm leading-6 text-slate-500">{staff ? 'Record a request made at the front desk for a registered patient.' : 'The front desk will review your request and prepare the document for release.'}</p>
      {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}{unconfirmed && <p className="mt-2">Retry this same submission to confirm its result. Reload request history before creating a different request.</p>}</div>}
      <fieldset disabled={busy || unconfirmed} className="space-y-4 disabled:opacity-70">
        {staff && <div className="space-y-3">
          <label className="block text-sm font-semibold">Find patient by name<input aria-label="Find patient by name" className={input} value={search} onChange={event => { setSearch(event.target.value); setDirectory(previous => ({ ...previous, loading: true, error: '' })); }} placeholder="Type the beginning of a patient's name" /></label>
          {directory.error ? <div role="alert" className="text-sm text-red-700">{directory.error}<button type="button" className="ml-2 font-semibold underline" onClick={() => setDirectory(previous => ({ ...previous, loading: true, retry: previous.retry + 1 }))}>Retry patient directory</button></div>
            : <label className="block text-sm font-semibold">Patient<select aria-label="Patient" required className={input} value={patient?.id || ''} disabled={directory.loading} onChange={event => setPatient(directory.patients.find(row => row.id === event.target.value) || null)}>
              <option value="">{directory.loading ? 'Loading patients…' : 'Choose a patient'}</option>
              {patient && !directory.patients.some(row => row.id === patient.id) && <option value={patient.id}>{patient.name}</option>}
              {directory.patients.map(row => <option key={row.id} value={row.id}>{row.name}{medicalRecordNumber(row) ? ` · MRN: ${medicalRecordNumber(row)}` : ''}</option>)}
            </select></label>}
          {!directory.loading && !directory.error && !directory.patients.length && <p className="text-xs text-slate-500">No matching patients. Search another name or register the patient first.</p>}
          <p className="text-xs text-slate-500">Showing up to 100 matches. Narrow the name search to find a specific patient.</p>
        </div>}
        <label className="block text-sm font-semibold">Document type<select aria-label="Document type" className={input} value={type} onChange={event => setType(event.target.value)}>{DOCUMENT_TYPES.map(item => <option key={item}>{item}</option>)}</select></label>
        {(!staff || patientKey) && <fieldset className="space-y-2"><legend className="text-sm font-semibold">Which record? <span className="font-normal text-slate-500">(optional)</span></legend>
          <p className="text-xs text-slate-500">{type === 'Lab Report' ? 'Choose the verified lab result you need.' : 'Choose the visit this document is for.'} This helps the front desk prepare the right one.</p>
          <SourceRecordPicker rows={options.rows} loading={options.loading} error={options.error} value={sourceId} onChange={setSourceId}
            noneLabel="Not sure, or more than one: describe it in the reason below"
            emptyText={type === 'Lab Report' ? 'No verified lab results yet. Describe what you need in the reason.' : 'No completed visits yet. Describe what you need in the reason.'} />
        </fieldset>}
        <label className="block text-sm font-semibold">Reason for request<textarea aria-label="Reason for request" className={input} rows={4} required maxLength={3000} value={reason} onChange={event => setReason(event.target.value)} placeholder="For example, a copy of records for a follow-up visit" /></label>
      </fieldset>
      <div className="flex justify-end gap-3 border-t border-slate-100 pt-4 dark:border-slate-700">
        <button type="button" disabled={busy} onClick={onClose} className="rounded-xl px-4 py-2.5 text-sm font-semibold text-slate-600 dark:text-slate-300">Cancel</button>
        <button type="submit" disabled={busy || (staff && (!patient || Boolean(directory.error)))} className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50">{busy && <Loader2 size={16} className="animate-spin" />}{busy ? 'Submitting…' : unconfirmed ? 'Retry same submission' : 'Submit request'}</button>
      </div>
    </form>
  </Modal>;
}
