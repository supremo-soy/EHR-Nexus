import { useEffect, useState } from 'react';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import { formatClinicDateTime } from '../../utils/clinicalFormatters';

export default function FeedbackReview() {
  const [rows, setRows] = useState(null);
  const [selected, setSelected] = useState(null);
  const [outcome, setOutcome] = useState('');
  const [reason, setReason] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const { addToast } = useToast();
  const load = async () => { const result = await FrontendAPI.getAIFeedback(100); setRows(result.feedback); };
  useEffect(() => { let cancelled = false;
    FrontendAPI.getAIFeedback(100).then(result => { if (!cancelled) setRows(result.feedback); }).catch(() => {});
    return () => { cancelled = true; };
  }, []);
  const review = async event => {
    event.preventDefault(); setBusy(true); setError(null);
    try {
      await FrontendAPI.reviewAIFeedback(selected.id, { outcome, reason, expectedReviewStatus: selected.reviewStatus });
      addToast('Reviewed outcome recorded for offline evaluation. No model was changed.', 'success');
      setSelected(null); await load();
    } catch (error) { setError(error.message); }
    finally { setBusy(false); }
  };
  return <section className="space-y-4">
    <h1 className="text-2xl font-bold">Clinical AI feedback review</h1>
    <p>Latest 100 records in your authorized scope. Linked predictions can receive a documented outcome. Review does not enable training or approve a clinical model release.</p>
    {!rows ? <p role="status">Loading feedback...</p> : !rows.length ? <p>No feedback has been recorded in this scope.</p> : rows.map(row =>
      <article key={row.id} className="p-4 border rounded-xl space-y-2">
        <h2 className="font-semibold">{row.condition || 'Condition not recorded'} | Patient {row.patientId || 'Not linked'}</h2>
        <p>Action: {row.action} | {row.reviewStatus || 'Legacy record'} | {formatClinicDateTime(row.timestamp)}</p>
        <p>Prediction: {row.metadata?.predictionId || 'Unlinked'} | Clinical core: {row.metadata?.coreVersion || 'Not recorded'}</p>
        {row.reviewStatus === 'clinician-reviewed' && <p>Reviewed outcome: {row.outcome}. Rationale: {row.reviewReason}</p>}
        {row.predictionLinked && row.reviewStatus === 'pending-clinician-review' ? <button type="button" onClick={() => { setOutcome(''); setReason(''); setSelected(row); }} className="px-4 py-2 rounded-lg bg-blue-700 text-white">Record reviewed outcome</button> : !row.predictionLinked && <p>Unlinked legacy feedback requires offline reconciliation.</p>}
      </article>)}
    <Modal isOpen={!!selected} onClose={() => { if (!busy) setSelected(null); }} title="Record clinical outcome">
      <form onSubmit={review} className="p-6 space-y-4">
        <p>{selected?.condition} | Patient {selected?.patientId}. Confirm the outcome against the clinical record before submitting.</p>
        <label className="block">Reviewed clinical outcome<input required value={outcome} onChange={event => setOutcome(event.target.value)} className="block w-full p-2 border rounded-lg bg-transparent" /></label>
        <label className="block">Evidence and review rationale<textarea required minLength={10} value={reason} onChange={event => setReason(event.target.value)} className="block w-full p-2 border rounded-lg bg-transparent" /></label>
        {error && <p role="alert">{error}</p>}
        <button disabled={busy} className="px-4 py-2 bg-blue-700 text-white rounded-lg disabled:opacity-50">{busy ? 'Recording...' : 'Record reviewed outcome'}</button>
      </form>
    </Modal>
  </section>;
}
