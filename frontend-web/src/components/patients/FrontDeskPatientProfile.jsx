import LoadingRows from '../ui/LoadingRows';
import { useEffect, useState } from 'react';
import { LoaderCircle, Pencil, UserRound } from 'lucide-react';
import Modal from '../ui/Modal';
import PatientPortalInvitation from './PatientPortalInvitation';
import { FrontendAPI } from '../../services/api';
import { medicalRecordNumber } from '../../utils/recordPresentation';
import { patientName, patientDate, patientVisit } from '../../utils/patientDirectory';

const field=value=>typeof value==='string'&&value.trim()?value:'Not recorded';
function Profile({ patient, onClose, onEdit }) {
  const [record, setRecord] = useState(null), [error, setError] = useState(''), [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    FrontendAPI.getPatient(patient.id).then(value => {
      if (!value || value.id !== patient.id) throw new Error('The patient profile could not be confirmed.');
      if (active) setRecord(value);
    }).catch(cause => { if (active) setError(cause.message || 'Unable to load this profile.'); });
    return () => { active = false; };
  }, [patient.id, attempt]);
  return <div className="space-y-5 p-5 sm:p-6">
    <p className="text-xs text-slate-500 dark:text-slate-400">Front-desk contact and registration information.</p>
    {error ? <div role="alert" className="rounded-xl bg-slate-50 p-4 text-sm text-slate-800 dark:bg-slate-900/20 dark:text-slate-200">{error}<button type="button" className="ml-2 font-semibold underline" onClick={() => { setError(''); setRecord(null); setAttempt(value => value + 1); }}>Retry</button></div> : !record ? <><p role="status" className="flex items-center gap-2 py-5 text-sm text-slate-500"><LoaderCircle size={18} className="motion-safe:animate-spin" />Loading profile...</p><LoadingRows /></> : <>
      <div className="flex items-center gap-3 rounded-xl bg-teal-50/60 p-4 dark:bg-teal-900/15"><UserRound size={24} className="shrink-0 text-teal-600 dark:text-teal-300" aria-hidden="true" /><div><h3 className="font-semibold">{patientName(record)}</h3>{medicalRecordNumber(record) && <p className="mt-1 text-xs text-slate-500">MRN: {medicalRecordNumber(record)}</p>}</div></div>
      <dl className="grid gap-5 sm:grid-cols-2">{[['Email', field(record.email)], ['Phone', field(record.contactNumber || record.phone)], ['Date of birth', patientDate(record.dob)], ['Last visit', patientVisit(record.lastVisit)], ['Status', ['active','inactive','archived'].includes(String(record.status).toLowerCase()) ? record.status : 'Not recorded'], ['Address', field(record.address)]].map(([label,value]) => <div key={label}><dt className="text-xs text-slate-500 dark:text-slate-400">{label}</dt><dd className="mt-1 break-words text-sm font-medium">{value}</dd></div>)}</dl>
      <PatientPortalInvitation key={record.id} patient={record}/>
    </>}
    <div className="flex justify-end gap-2 border-t border-slate-100 pt-4 dark:border-slate-700"><button type="button" onClick={onClose} className="min-h-10 rounded-xl border border-slate-200 px-4 text-sm font-semibold dark:border-slate-600">Close</button>{record && <button type="button" onClick={() => onEdit(record)} className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-teal-600 px-4 text-sm font-semibold text-white hover:bg-teal-700"><Pencil size={15} />Edit information</button>}</div>
  </div>;
}
export default function FrontDeskPatientProfile({ patient, onClose, onEdit }) {
  return <Modal isOpen={Boolean(patient)} onClose={onClose} title="Patient profile" width="max-w-xl">{patient && <Profile key={patient.id} patient={patient} onClose={onClose} onEdit={onEdit}/>}</Modal>;
}
