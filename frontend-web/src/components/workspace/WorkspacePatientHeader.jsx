import { Calendar, ShieldAlert, UserRound } from 'lucide-react';
import { formatClinicalAge, formatDateOfBirth } from '../../utils/clinicalFormatters';

export default function WorkspacePatientHeader({patient, formData = {}, onReturn}) {
  const details = formData.allergyDetails ?? patient.allergyDetails ?? [];
  const allergies = typeof formData.allergies === 'string' ? formData.allergies.split(',').map(value=>value.trim()).filter(Boolean) : patient.allergies || [];
  const allergyStatus = formData.allergyStatus || patient.allergyStatus;
  const allergyText = details.map(item=>`${item.substance} (${item.reaction || 'reaction not recorded'})`).join(', ') || allergies.join(', ') || (allergyStatus === 'none-known' ? 'No known allergies (reviewed)' : 'History not reviewed');
  const age = !patient.dob && ['unknown','legacy-unverified','invalid-dob'].includes(patient.ageProvenance) ? 'Age unverified' : formatClinicalAge(patient);
  return <div className="flex flex-wrap items-center justify-between gap-3">
    <div className="flex min-w-0 basis-full items-center gap-3 sm:basis-0 sm:flex-1">
      <span className="hidden h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-primary sm:flex dark:bg-blue-950 dark:text-blue-300"><UserRound size={20}/></span>
      <div className="min-w-0"><h2 className="break-words text-base font-semibold text-slate-900 dark:text-white">{patient.name}</h2>
        <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-slate-500 dark:text-slate-400"><span>{age}</span><span>DOB: {formatDateOfBirth(patient.dob) || 'Not recorded'}</span><span className="inline-flex items-center gap-1"><Calendar size={12}/>{formData.appointmentId ? 'Scheduled encounter' : 'Unscheduled encounter'}</span></div>
      </div>
    </div>
    <div className="flex max-w-full items-start gap-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800 dark:bg-amber-950/40 dark:text-amber-200"><ShieldAlert size={14} className="mt-0.5 shrink-0"/><p className="break-words"><span className="font-semibold">Allergies: </span>{allergyText}</p></div>
    <button type="button" onClick={onReturn} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold lg:hidden dark:border-slate-600">Dashboard</button>
  </div>;
}
