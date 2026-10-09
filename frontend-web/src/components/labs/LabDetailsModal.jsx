import { useState } from 'react';
import Modal from '../ui/Modal';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../ui/ToastProvider';

export default function LabDetailsModal({ isOpen, onClose, lab, onReviewed }) {
  const { userRole } = useAuth();
  const { addToast } = useToast();
  const [observations, setObservations] = useState(JSON.stringify(lab?.biomarkers || [], null, 2));
  const [saving, setSaving] = useState(false);
  if (!lab) return null;
  const canReview = ['Doctor', 'Healthcare Worker', 'Administrator'].includes(userRole) && lab.sourceCollection !== 'laboratories' && lab.state !== 'verified';
  const verify = async () => {
    setSaving(true);
    try {
      const biomarkers = JSON.parse(observations);
      const result = await FrontendAPI.reviewLabResult(lab.id, { expectedRevision: lab.revision, state: 'verified', biomarkers });
      onReviewed?.({ ...lab, biomarkers, revision: result.revision, state: 'verified', status: 'verified' });
      addToast('Result verified and linked order completed.', 'success');
    } catch (error) { addToast(error.message, 'error'); }
    finally { setSaving(false); }
  };
  return <Modal isOpen={isOpen} onClose={onClose} title={`Lab Report: ${lab.test || 'Result'}`} width="max-w-3xl">
    <div className="p-6 space-y-4">
      <p>{lab.patient} · <strong>{lab.state || 'unreviewed-legacy'}</strong></p>
      <p>{lab.notes}</p>
      {lab.fileUrl && <button className="underline" onClick={() => FrontendAPI.viewDocument(lab.fileUrl).catch(error => addToast(error.message, 'error'))}>Open original report</button>}
      <table className="w-full text-left"><thead><tr><th>Observation</th><th>Value</th><th>Unit</th><th>Source range</th></tr></thead>
        <tbody>{(lab.biomarkers || []).map((bm, i) => <tr key={i}><td>{bm.name}</td><td>{String(bm.value)}</td><td>{bm.unit || 'Unrecorded'}</td><td>{typeof bm.referenceRange === 'object' ? JSON.stringify(bm.referenceRange) : bm.referenceRange || bm.ref || 'Unrecorded'}</td></tr>)}</tbody>
      </table>
      {canReview && <><label htmlFor="review-observations">Review observations against the original report (name, value, unit and referenceRange)</label>
        <textarea id="review-observations" value={observations} onChange={e => setObservations(e.target.value)} rows={10} className="w-full border rounded p-3 font-mono text-sm" />
        <button disabled={saving} onClick={verify} className="bg-primary text-white px-4 py-2 rounded">{saving ? 'Verifying…' : 'Verify reviewed result'}</button></>}
      {lab.state !== 'verified' && <p role="status">Unverified results are excluded from clinical calculations and trends.</p>}
    </div>
  </Modal>;
}
