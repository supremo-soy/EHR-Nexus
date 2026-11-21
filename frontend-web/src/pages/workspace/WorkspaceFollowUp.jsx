import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { useNavigate, useOutletContext, useLocation } from 'react-router-dom';
import { ArrowLeft, Calendar, Check, FileSignature, LoaderCircle, Pencil, Pill, RefreshCw, Save } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import { useAuth } from '../../context/AuthContext';
import { FrontendAPI } from '../../services/api';
import PrescribingReview from '../../components/consultations/PrescribingReview';
import { completionPatientUpdate, proposedMedications } from '../../utils/clinicalCommands';
import { consultationReviewIssues, followUpDay } from '../../utils/consultationReview';
import { appointmentDate, appointmentTime, clinicToday, displayAppointmentDate } from '../../utils/appointmentPresentation';

const quiet = 'inline-flex min-h-11 items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-semibold hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800 dark:hover:bg-slate-700';
const card = 'rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 dark:border-slate-700 dark:bg-slate-800';

export default function WorkspaceFollowUp() {
  const { patient, formData, setFormData, ordersMeds = [], ordersLabs = [], draft } = useOutletContext();
  const navigate = useNavigate(), location = useLocation();
  const { addToast } = useToast();
  const { currentUser, userRole, userProfile } = useAuth();
  // The server refuses to sign a prescription without the prescriber's PRC number (or license); say so before signing.
  const prescriberId = [userProfile?.prcNumber, userProfile?.license].some(value => typeof value === 'string' && value.trim());
  const ptrRecorded = typeof userProfile?.ptrNumber === 'string' && Boolean(userProfile.ptrNumber.trim());
  const [busy, setBusy] = useState(false), [saving, setSaving] = useState(false), [error, setError] = useState('');
  const [availability, setAvailability] = useState({ key: '', state: 'idle', slots: [] });
  const [attempt, setAttempt] = useState(0);
  const locked = useRef(false), mounted = useRef(false);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  const pending = Boolean(formData.completionCommand);
  const ready = draft.ready && !draft.recoverableDraft && !draft.conflict;
  const canEdit = userRole === 'Doctor' && ready && !pending && !busy && !saving;
  const selectedInterval = formData.followUpInterval || '';
  const followUpTime = formData.followUpTime || '';
  const candidateDate = selectedInterval === 'custom' ? appointmentDate(formData.followUpDate) : followUpDay(selectedInterval);
  const followDate = candidateDate && candidateDate >= clinicToday() ? candidateDate : '';
  const availabilityKey = `${currentUser?.uid}:${followDate}:${attempt}`;
  const slotReady = availability.key === availabilityKey && availability.state === 'ready' && availability.slots.includes(followUpTime);
  const inputIssues = consultationReviewIssues(formData, ordersMeds, ordersLabs);
  const proposed = useMemo(() => proposedMedications(ordersMeds), [ordersMeds]);
  const patientChanges = completionPatientUpdate(patient, formData);
  const reviewKey = JSON.stringify([patient.id, proposed, patientChanges]);
  const stableChanges = useMemo(() => JSON.parse(reviewKey)[2], [reviewKey]);
  const reviewChanged = useCallback(review => setFormData(previous => previous.completionCommand ? previous : ({ ...previous, medicationReview: review })), [setFormData]);
  const back = () => navigate(`/workspace/${patient.id}/summary${location.search}`);

  useEffect(() => {
    if (!followDate || pending || userRole !== 'Doctor') return;
    let active = true;
    FrontendAPI.getDoctorAvailability(currentUser.uid, followDate, { durationMinutes: 30 }).then(slots => {
      if (!Array.isArray(slots)) throw new Error('Available times could not be read. Please retry.');
      if (active) setAvailability({ key: availabilityKey, state: 'ready', slots });
    }).catch(failure => { if (active) setAvailability({ key: availabilityKey, state: 'error', slots: [], error: failure.message || 'Could not load available times.' }); });
    return () => { active = false; };
  }, [followDate, pending, userRole, currentUser?.uid, availabilityKey]);

  const saveDraft = async () => {
    if (locked.current || !canEdit) return;
    locked.current = true; setSaving(true); setError('');
    try {
      const result = await draft.saveDraft();
      if (!mounted.current) return;
      if (result?.isCurrent === false) throw new Error('The consultation changed during saving. Review and save again.');
      addToast('Consultation draft saved. The visit remains unsigned.', 'success');
    } catch (failure) { if (mounted.current) setError(failure.message || 'Draft save failed. Your inputs are still here.'); }
    finally { locked.current = false; if (mounted.current) setSaving(false); }
  };

  const handleComplete = async () => {
    if (locked.current || userRole !== 'Doctor' || !ready) return;
    locked.current = true; setBusy(true); setError('');
    let sent = false;
    const previousCommand = formData.completionCommand;
    let command;
    try {
      if (!previousCommand) {
        if (inputIssues.length) throw new Error('Complete the missing or invalid inputs in Summary before signing.');
        if (selectedInterval && (!followDate || !slotReady)) throw new Error('Choose an available follow-up time before signing.');
        const approval = formData.medicationReview;
        if (proposed.length && (!approval?.fingerprint || !approval.coverageAcknowledged || (approval.reason?.trim().length || 0) < 10)) throw new Error('Complete the prescribing review and its rationale before signing.');
      }
      command = previousCommand || {
        idempotencyKey: crypto.randomUUID(), patientId: patient.id,
        ...(formData.id ? { consultationId: formData.id, expectedRevision: formData.revision } : {}),
        ...(formData.appointmentId ? { appointmentId: formData.appointmentId } : {}),
        soap: Object.fromEntries(['subjective', 'objective', 'assessment', 'plan'].map(key => [key, formData[key] || ''])),
        finalDiagnosis: formData.finalDiagnosis || '', patientUpdate: patientChanges,
        medications: proposed,
        ...(proposed.length ? { medicationReview: formData.medicationReview } : {}),
        labs: ordersLabs.map(({ name, priority }) => ({ name, priority })),
        ...(selectedInterval ? { followUp: { date: followDate, time: followUpTime, durationMinutes: 30 } } : {})
      };
      // Persist the exact command before sending; ambiguous retries must use it unchanged.
      setFormData(previous => ({ ...previous, completionCommand: command }));
      const saved = await draft.saveDraft({ ...formData, completionCommand: command });
      if (!mounted.current) return;
      if (saved?.isCurrent === false) throw new Error('The consultation changed while saving. Review it before signing.');
      sent = true;
      const result = await FrontendAPI.completeEncounter(command, currentUser.uid);
      if (!mounted.current) return;
      if (result.completion?.status !== 'Finalized') throw new Error('Signing was not acknowledged. Retry this completion.');
      try { await draft.clearDraft(); } catch { if (mounted.current) addToast('Encounter signed. Draft cleanup failed; discard the recovered draft on your next visit.', 'info'); }
      if (!mounted.current) return;
      addToast(result.prescriptionPdf === 'pending' ? 'Encounter signed and records saved. The prescription PDF could not be prepared automatically; use Generate PDF in Orders.' : 'Encounter signed and records saved.', 'success');
      navigate('/dashboard');
    } catch (failure) {
      if (!mounted.current) return;
      // A failed draft write never sent a signing request. Keep the inputs editable.
      if (command && ((!sent && !previousCommand) || (sent && [400, 401, 403, 404, 409, 422].includes(failure.status)))) {
        setFormData(previous => previous.completionCommand?.idempotencyKey === command.idempotencyKey ? { ...previous, completionCommand: undefined } : previous);
      }
      setError(failure.message || 'Signing failed. No completion was confirmed.');
      addToast(failure.message || 'Signing failed. No completion was confirmed.', 'error');
    } finally { locked.current = false; if (mounted.current) setBusy(false); }
  };

  if (userRole !== 'Doctor') return <p role="status">A doctor must review and sign the consultation.</p>;
  return <div className="mx-auto max-w-5xl space-y-5 pb-4 text-slate-800 dark:text-slate-100">
    <header className="flex flex-wrap items-start justify-between gap-4"><div><p className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Final step</p><h1 className="text-3xl font-bold tracking-tight">Follow-up & finalization</h1><p className="mt-2 max-w-xl text-sm leading-relaxed text-slate-500 dark:text-slate-400">Arrange the next visit, review prescriptions, and sign the consultation for {patient.name}.</p></div><button type="button" onClick={saveDraft} disabled={!canEdit} className={quiet}><Save size={16}/>{saving ? 'Saving...' : 'Save draft'}</button></header>
    {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800 dark:border-red-900 dark:bg-red-950 dark:text-red-200">{error}</p>}
    {!ready && <p role="status" className="rounded-xl bg-amber-50 p-4 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200">Resolve draft loading, recovery, or conflict above before saving or signing.</p>}
    {pending && <div role="status" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-relaxed text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-200"><p className="font-semibold">Signing status is unconfirmed</p><p className="mt-1">Inputs are locked. Retry the saved signing request to confirm its outcome without issuing duplicate orders.</p></div>}
    <section className={card} aria-label="Final consultation check"><div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-xs font-medium text-slate-500 dark:text-slate-400">Recorded diagnosis</p><h2 className="mt-1 whitespace-pre-wrap break-words text-lg font-semibold">{formData.finalDiagnosis || 'Not entered'}</h2></div><button type="button" disabled={busy || saving} onClick={back} className={quiet}><Pencil size={15}/>Review all inputs</button></div><div className="mt-4 flex flex-wrap gap-3 border-t border-slate-100 pt-4 text-xs text-slate-500 dark:border-slate-700 dark:text-slate-400"><span>{ordersMeds.length} prescriptions</span><span>{ordersLabs.length} lab requests</span><span>{pending ? 'Saved request awaiting confirmation' : inputIssues.length ? `${inputIssues.length} incomplete or invalid inputs` : 'Required consultation inputs complete'}</span></div>{!pending && inputIssues.length > 0 && <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-amber-800 dark:text-amber-300">{inputIssues.map((issue, index) => <li key={index}>{issue.message}</li>)}</ul>}</section>

    <section className={card} aria-label="Follow-up appointment"><h2 className="flex items-center gap-2 font-semibold"><Calendar size={20} className="text-blue-600"/>Follow-up appointment</h2><p className="mt-2 text-sm text-slate-500 dark:text-slate-400">Choose a return interval and an available 30-minute slot. All times use Asia/Manila.</p><fieldset disabled={!canEdit} className="mt-5 min-w-0 space-y-4"><label className="block text-sm font-medium">Return interval<select aria-label="Return interval" value={selectedInterval} onChange={event => { setError(''); setFormData(previous => ({ ...previous, followUpInterval: event.target.value, followUpTime: '' })); }} className="mt-2 min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900"><option value="">No follow-up scheduled</option><option value="1w">In 1 week</option><option value="2w">In 2 weeks</option><option value="1m">In 1 month</option><option value="3m">In 3 months</option><option value="custom">Choose a specific date</option></select></label>
      {selectedInterval === 'custom' && <label className="block text-sm font-medium">Follow-up date<input type="date" aria-label="Follow-up date" min={clinicToday()} value={formData.followUpDate || ''} onChange={event => setFormData(previous => ({ ...previous, followUpDate: event.target.value, followUpTime: '' }))} className="mt-2 block min-h-11 w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-600 dark:bg-slate-900"/>{!followDate && <span className="mt-2 block text-xs text-amber-800 dark:text-amber-300">Choose today or a future date.</span>}</label>}
      {followDate && !pending && <div><p className="text-sm font-semibold">{displayAppointmentDate(followDate, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })}</p>{availability.key !== availabilityKey ? <p role="status" className="mt-3 flex items-center gap-2 text-sm text-slate-500"><LoaderCircle size={16} className="animate-spin"/>Checking available times...</p> : availability.state === 'error' ? <div role="alert" className="mt-3 text-sm text-red-700 dark:text-red-300"><p>{availability.error}</p><button type="button" className={quiet+' mt-3'} onClick={() => setAttempt(value => value + 1)}><RefreshCw size={15}/>Retry availability</button></div> : !availability.slots.length ? <p role="status" className="mt-3 rounded-xl bg-slate-50 p-4 text-sm text-slate-600 dark:bg-slate-900 dark:text-slate-300">No available times for this date. Choose another return interval or select a specific date.</p> : <><div role="group" aria-label="Available follow-up times" className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-5">{availability.slots.map(time => <label key={time} className="cursor-pointer"><input type="radio" name="follow-up-time" aria-label={appointmentTime(time).label} checked={followUpTime === time} onChange={() => setFormData(previous => ({ ...previous, followUpTime: time }))} className="peer sr-only"/><span className={`flex min-h-11 items-center justify-center rounded-xl border px-2 text-xs font-semibold peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-blue-500 ${followUpTime === time ? 'border-blue-600 bg-blue-600 text-white' : 'border-slate-200 hover:border-blue-400 dark:border-slate-600'}`}>{appointmentTime(time).label}</span></label>)}</div>{followUpTime && !slotReady && <p role="alert" className="mt-3 text-sm text-amber-800 dark:text-amber-300">The saved time is no longer available. Choose another time.</p>}<p className="mt-3 text-xs text-slate-500 dark:text-slate-400">Availability is checked again when signing.</p></>}</div>}
      {pending && formData.completionCommand.followUp && <p className="text-sm">Saved request: {displayAppointmentDate(formData.completionCommand.followUp.date)} at {appointmentTime(formData.completionCommand.followUp.time).label}</p>}
    </fieldset></section>

    {ordersMeds.length > 0 && <><section className={card} aria-label="Proposed prescriptions"><h2 className="flex items-center gap-2 font-semibold"><Pill size={20} className="text-blue-600"/>Proposed prescriptions</h2><p className="mt-2 text-xs text-slate-500 dark:text-slate-400">Unsigned orders. Use Summary to change medication instructions.</p>{!prescriberId ? <p role="alert" className="mt-3 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-200">Add your PRC number in Settings › Professional details before signing. Prescriptions are not issued without the prescriber's PRC number.</p> : !ptrRecorded && <p role="note" className="mt-3 rounded-xl bg-slate-50 p-3 text-xs text-slate-600 dark:bg-slate-900/40 dark:text-slate-300">Your PTR number is not recorded, so it will not appear on this prescription. Add it in Settings › Professional details.</p>}<ul className="mt-4 divide-y divide-slate-100 dark:divide-slate-700">{ordersMeds.map((med, index) => <li key={med.id ?? index} className="py-3 first:pt-0 last:pb-0"><p className="break-words text-sm font-semibold">{med.name} <span className="font-normal text-slate-500 dark:text-slate-400">{med.dosage}</span></p><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{med.frequency} / {med.duration}</p></li>)}</ul></section>{!pending && <fieldset disabled={!canEdit} className="min-w-0"><PrescribingReview key={reviewKey} patientId={patient.id} medications={proposed} patientUpdate={stableChanges} onChange={reviewChanged}/></fieldset>}</>}
    <footer className="lg:sticky bottom-0 z-10 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-lg dark:border-slate-700 dark:bg-slate-800"><button type="button" disabled={busy || saving} onClick={back} aria-label="Back to summary" className={quiet}><ArrowLeft size={16}/><span className="sm:hidden">Summary</span><span className="hidden sm:inline">Back to summary</span></button><div className="flex flex-1 flex-wrap items-center justify-end gap-3"><p className="hidden max-w-xs text-xs leading-relaxed lg:block text-slate-500 dark:text-slate-400">Signing saves the visit, issues orders, and books any selected follow-up.</p><button type="button" aria-label={pending ? 'Retry saved signing request' : 'Complete Session & Finalize'} onClick={handleComplete} disabled={busy || saving || !ready} className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-3 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50">{busy ? <LoaderCircle size={18} className="animate-spin"/> : pending ? <RefreshCw size={18}/> : <FileSignature size={18}/>}<span className="sm:hidden">{busy ? 'Finalizing...' : pending ? 'Retry signing' : 'Sign & finalize'}</span><span className="hidden sm:inline">{busy ? 'Finalizing session...' : pending ? 'Retry saved signing request' : 'Complete Session & Finalize'}</span>{!busy && !pending && <Check size={16} className="hidden sm:block"/>}</button></div></footer>
  </div>;
}
