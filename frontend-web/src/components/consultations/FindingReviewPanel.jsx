import { useState, useRef } from 'react';

const options = {assertion:['affirmed','negated','uncertain'],temporality:['current','historical'],experiencer:['patient','family']};
const labels = {assertion:'Finding status',temporality:'Timing',experiencer:'Applies to'};
const button = 'min-h-10 rounded-lg border border-slate-200 px-3 text-xs font-semibold hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:hover:bg-slate-700';

export default function FindingReviewPanel({result, onCorrect, disabled = false}) {
  const [editing,setEditing] = useState(null);
  const [corrected,setCorrected] = useState({});
  const [reason,setReason] = useState('');
  const [saving,setSaving] = useState(false);
  const [error,setError] = useState('');
  const requestRef = useRef(null);
  const findings = result?.findingEvidence || [];
  if (!findings.length) return null;
  const start = finding => {
    setEditing(finding.findingId);setCorrected(Object.fromEntries(Object.keys(options).map(key=>[key,finding[key]])));
    setReason('');setError('');requestRef.current=null;
  };
  const save = async finding => {
    const payload = {findingId:finding.findingId,contextHash:result.contextHash,corrected,reason:reason.trim()};
    const signature = JSON.stringify(payload);
    if (requestRef.current?.signature !== signature) requestRef.current={signature,id:crypto.randomUUID()};
    setSaving(true);setError('');
    try { await onCorrect(result.taskId,{...payload,requestId:requestRef.current.id});setEditing(null); }
    catch (failure) { setError(failure.message || 'Correction could not be saved. Retry before rerunning.'); }
    finally { setSaving(false); }
  };
  return <details className="mb-4 rounded-xl border border-slate-200 bg-slate-50/50 p-4 dark:border-slate-700 dark:bg-slate-900/30">
    <summary className="cursor-pointer text-sm font-semibold">Extracted findings and source notes <span className="ml-2 text-xs font-normal text-slate-500">{findings.length} mentions · {result.findingReviews?.length || 0} saved corrections</span></summary>
    <p className="mt-2 text-xs leading-5 text-slate-500 dark:text-slate-400">Review the interpretation against the original notes. A correction requires a reason and is saved in the review history before analysis runs again. Source notes remain available for comparison.</p>
    <ul className="mt-3 space-y-3">{findings.map((finding,index)=><li key={finding.findingId || index} className="rounded-lg border border-slate-200 bg-white p-3 dark:border-slate-700 dark:bg-slate-800">
      <div className="flex flex-wrap items-start justify-between gap-2"><div><strong className="text-sm capitalize">{finding.concept}</strong><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{finding.assertion} · {finding.temporality} · {finding.experiencer}{finding.conflicting ? ' · conflicting statements; excluded' : ''}{finding.reviewId ? ' · clinician corrected' : ''}</p></div>
        {finding.findingId && result.taskId && <button type="button" className={button} disabled={disabled || saving} onClick={()=>start(finding)} aria-label={`Correct ${finding.concept} mention ${index+1}`}>Correct interpretation</button>}</div>
      <blockquote className="mt-2 break-words border-l-2 border-slate-200 pl-3 text-xs leading-5 text-slate-600 dark:text-slate-300">{finding.source}: “{finding.sourceText}”</blockquote>
      {editing === finding.findingId && <div className="mt-3 space-y-3 border-t border-slate-100 pt-3 dark:border-slate-700">
        <div className="grid gap-3 sm:grid-cols-3">{Object.entries(options).map(([key,values])=><label key={key} className="text-xs font-medium">{labels[key]}<select aria-label={labels[key]} value={corrected[key]} disabled={saving} onChange={event=>setCorrected({...corrected,[key]:event.target.value})} className="mt-1 block min-h-10 w-full rounded-lg border border-slate-200 bg-white px-2 text-sm dark:border-slate-600 dark:bg-slate-900">{values.map(value=><option key={value}>{value}</option>)}</select></label>)}</div>
        <label className="block text-xs font-medium">Reason for correction<textarea aria-label="Reason for correction" value={reason} disabled={saving} maxLength={1000} onChange={event=>setReason(event.target.value)} className="mt-1 block min-h-20 w-full rounded-lg border border-slate-200 bg-white p-2 text-sm dark:border-slate-600 dark:bg-slate-900" placeholder="Explain the interpretation using the source notes (at least 10 characters)."/></label>
        {error && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
        <div className="flex flex-wrap gap-2"><button type="button" className={button} disabled={disabled || saving || reason.trim().length < 10 || Object.keys(options).every(key=>finding[key] === corrected[key])} onClick={()=>save(finding)}>{saving ? 'Saving correction…' : 'Save correction & rerun'}</button><button type="button" disabled={saving} className={button} onClick={()=>setEditing(null)}>Cancel</button></div>
      </div>}
    </li>)}</ul>
    {result.findingReviews?.length > 0 && <details className="mt-4 border-t border-slate-200 pt-3 dark:border-slate-700"><summary className="cursor-pointer text-xs font-semibold">Saved correction history</summary><ol className="mt-2 list-decimal space-y-3 pl-5">{result.findingReviews.map(review=><li key={review.id} className="text-xs leading-5"><strong>{review.concept}</strong><p>{Object.keys(options).filter(key=>review.original[key] !== review.corrected[key]).map(key=>`${labels[key]}: ${review.original[key]} → ${review.corrected[key]}`).join('; ')}</p><p>{review.reason}</p><p className="text-slate-500">Saved {new Date(review.reviewedAt).toLocaleString()}</p></li>)}</ol></details>}
  </details>;
}
