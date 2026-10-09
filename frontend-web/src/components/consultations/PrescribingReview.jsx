import { useEffect, useState } from 'react';
import { FrontendAPI } from '../../services/api';

export default function PrescribingReview({ patientId, medications, patientUpdate, onChange }) {
  const [revision, setRevision] = useState(0);
  const key = JSON.stringify([patientId, medications, patientUpdate, revision]);
  return <section className="border rounded-xl p-5 my-5 space-y-3" aria-label="Prescribing review">
    <h3 className="font-bold">Review proposed prescriptions</h3>
    <button type="button" onClick={() => setRevision(value => value + 1)}>Refresh medication and allergy record</button>
    <ReviewRecord key={key} patientId={patientId} medications={medications} patientUpdate={patientUpdate} onChange={onChange} />
  </section>;
}

function ReviewRecord({ patientId, medications, patientUpdate, onChange }) {
  const [report, setReport] = useState(null);
  const [error, setError] = useState('');
  const [approval, setApproval] = useState({ coverageAcknowledged: false, unknownAllergiesAcknowledged: false, overrideConflictIds: [], reason: '' });
  useEffect(() => {
    let active = true;
    onChange(undefined);
    FrontendAPI.reviewPrescribing(patientId, medications, patientUpdate).then(result => {
      if (active) setReport(result);
    }).catch(err => { if (active) setError(err.message || 'Prescribing review unavailable. Signing is blocked.'); });
    return () => { active = false; };
  }, [patientId, medications, patientUpdate, onChange]);
  const change = fields => {
    const next = { ...approval, ...fields };
    setApproval(next);
    onChange({ ...next, fingerprint: report.fingerprint });
  };
  return <>
    {error && <p role="alert">{error}</p>}
    {!report && !error && <p role="status">Loading the current medication and allergy record…</p>}
    {report && <>
      <p className="text-sm">{report.coverage}</p>
      <p className="text-sm">Active medications: {report.activeMedications.map(m => `${m.name} ${m.dosage || ''}`).join(', ') || 'No active medication entries recorded'}</p>
      {report.unsupportedIngredients.length > 0 && <p role="alert">Unsupported ingredients: {report.unsupportedIngredients.join(', ')}. Consult a current drug reference.</p>}
      <label className="block"><input type="checkbox" checked={approval.coverageAcknowledged} onChange={e => change({ coverageAcknowledged: e.target.checked })} /> I reviewed the regimen and acknowledge the limited screening coverage.</label>
      {report.allergyStatus === 'unknown' && <label className="block"><input type="checkbox" checked={approval.unknownAllergiesAcknowledged} onChange={e => change({ unknownAllergiesAcknowledged: e.target.checked })} /> Allergy history remains unknown. I reviewed and documented this uncertainty.</label>}
      {report.conflicts.map(conflict => <div key={conflict.id} className="border border-orange-300 rounded p-3">
        <strong>{conflict.severity}: {conflict.title}</strong><p>{conflict.description}</p>
        <label><input type="checkbox" checked={approval.overrideConflictIds.includes(conflict.id)} onChange={e => change({ overrideConflictIds: e.target.checked ? [...approval.overrideConflictIds, conflict.id] : approval.overrideConflictIds.filter(id => id !== conflict.id) })} /> I reviewed this conflict and explicitly override it for the documented reason.</label>
      </div>)}
      <label className="block">Clinical review rationale (required)
        <textarea value={approval.reason} onChange={e => change({ reason: e.target.value })} className="block w-full border rounded p-2" rows={3} minLength={10} />
      </label>
      <p className="text-sm">Signing rechecks the current record. A changed medication or allergy history requires a fresh review.</p>
    </>}
  </>;
}
