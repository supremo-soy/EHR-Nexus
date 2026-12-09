import LoadingRows from '../../components/ui/LoadingRows';
import { useState } from 'react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import useClinicLoad from '../../hooks/useClinicLoad';
import { adminInput, adminPanel } from '../../utils/adminPresentation';
import { Notices } from './ClinicStaff';

export default function ClinicDetails() {
  const { currentUser } = useAuth();
  return <Details key={currentUser?.uid} />;
}

function Details() {
  const { data: clinic, loading, busy, error, notice, perform } = useClinicLoad(() => FrontendAPI.getClinicOverview());
  const [draft, setDraft] = useState(null);
  const [problem, setProblem] = useState('');
  const form = draft || clinic;
  const save = async event => {
    event.preventDefault();
    if (!form.phone.trim() && !form.email.trim()) { setProblem('Enter a clinic phone number or email address.'); return; }
    const { startTime = '', endTime = '' } = form;
    if ((startTime || endTime) && (!startTime || !endTime || startTime >= endTime)) { setProblem('Enter a start time before the end time, or leave both empty.'); return; }
    setProblem('');
    const saved = await perform(() => FrontendAPI.saveClinicOverview({ address: form.address, phone: form.phone, email: form.email, startTime, endTime, expectedRevision: clinic.revision }), 'Clinic details saved.');
    if (saved) setDraft(null);
  };
  return <div className="mx-auto max-w-2xl space-y-5">
    <header><p className="text-xs font-semibold uppercase tracking-widest text-blue-600 dark:text-blue-300">Clinic administration</p><h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">Clinic details</h1><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">The address and contact are printed on prescriptions and clinic documents.</p></header>
    <Notices error={problem || error} notice={notice} />
    {loading && !clinic && <><p role="status" className="text-sm">Loading clinic details…</p><LoadingRows /></>}
    {form && <form onSubmit={save} className={adminPanel + ' space-y-4 p-5'} aria-label="Clinic details"><fieldset disabled={busy} className="space-y-4">
      <div><p className="text-sm font-semibold">{clinic.name}</p><p className="text-xs text-slate-500 dark:text-slate-400">The clinic name and permit numbers were verified. Ask EHR Nexus to change them.</p>
        {[['Business permit', clinic.businessPermitNumber], ['DOH license', clinic.dohLicenseNumber]].filter(([, value]) => value).map(([label, value]) => <p key={label} className="mt-1 text-xs">{label}: <span className="font-mono">{value}</span></p>)}</div>
      <label className="block text-sm font-semibold">Address<input name="address" required maxLength={250} className={adminInput + ' mt-1 w-full'} value={form.address} onChange={event => setDraft({ ...form, address: event.target.value })} /></label>
      <div className="grid gap-4 sm:grid-cols-2"><label className="block text-sm font-semibold">Phone<input name="phone" type="tel" maxLength={60} className={adminInput + ' mt-1 w-full'} value={form.phone} onChange={event => setDraft({ ...form, phone: event.target.value })} /></label>
        <label className="block text-sm font-semibold">Email<input name="email" type="email" maxLength={120} className={adminInput + ' mt-1 w-full'} value={form.email} onChange={event => setDraft({ ...form, email: event.target.value })} /></label></div>
      <p className="text-xs text-slate-500 dark:text-slate-400">Enter at least a phone number or an email address.</p>
      <div className="grid gap-4 sm:grid-cols-2">{[['startTime', 'Start time'], ['endTime', 'End time']].map(([key, label]) => <label key={key} className="block text-sm font-semibold">{label}<input name={key} type="time" className={adminInput + ' mt-1 w-full'} value={form[key] || ''} onChange={event => setDraft({ ...form, [key]: event.target.value })} /></label>)}</div>
      <p className="text-xs text-slate-500 dark:text-slate-400">Appointments are offered within these hours. If empty, 9:00 AM to 5:00 PM is used unless a doctor has set their own hours.</p>
      <button disabled={!draft} className="inline-flex min-h-11 items-center justify-center rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50">{busy ? 'Saving…' : 'Save clinic details'}</button>
    </fieldset></form>}
  </div>;
}
