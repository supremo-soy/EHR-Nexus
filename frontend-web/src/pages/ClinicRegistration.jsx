import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft, Building2, CheckCircle2, FileCheck2, LoaderCircle, UserRound } from 'lucide-react';
import BrandLogo from '../components/ui/BrandLogo';
import { FrontendAPI } from '../services/api';
import { registrationProblem } from '../utils/clinicRegistration';

const input = 'mt-1.5 block min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500/30 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100';
const blank = { clinicName: '', address: '', phone: '', email: '', f_name: '', m_name: '', l_name: '', suffix: '', adminEmail: '', adminPhone: '', businessPermitNumber: '', dohLicenseNumber: '', confirmed: false };
const sections = [
  ['Clinic details', 'Shown to patients and printed on clinic documents.', Building2, [
    ['clinicName', 'Clinic name', { required: true, maxLength: 150, wide: true, autoComplete: 'organization' }],
    ['address', 'Complete address', { required: true, maxLength: 250, wide: true, autoComplete: 'street-address' }],
    ['phone', 'Clinic phone', { type: 'tel', maxLength: 60, hint: 'Optional if you give a clinic email' }],
    ['email', 'Clinic email', { type: 'email', maxLength: 120, hint: 'Optional if you give a clinic phone' }]]],
  ['Permit', 'EHR Nexus checks this before approving. Enter at least one.', FileCheck2, [
    ['businessPermitNumber', 'Business permit number', { maxLength: 60 }],
    ['dohLicenseNumber', 'DOH license number', { maxLength: 60 }]]],
  ['Clinic administrator', 'This person manages the clinic’s doctors and secretaries. Use an email with no EHR Nexus account yet.', UserRound, [
    ['f_name', 'First name', { required: true, maxLength: 150, autoComplete: 'given-name' }],
    ['l_name', 'Last name', { required: true, maxLength: 150, autoComplete: 'family-name' }],
    ['m_name', 'Middle name (optional)', { maxLength: 150, autoComplete: 'additional-name' }],
    ['suffix', 'Suffix (optional)', { maxLength: 25, autoComplete: 'honorific-suffix' }],
    ['adminPhone', 'Mobile number', { required: true, type: 'tel', maxLength: 40, autoComplete: 'tel' }],
    ['adminEmail', 'Email for sign-in', { required: true, type: 'email', maxLength: 254, wide: true, autoComplete: 'email', hint: 'The setup link is sent here after approval' }]]],
];

export default function ClinicRegistration() {
  const [form, setForm] = useState(blank);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [reference, setReference] = useState('');
  const lock = useRef(false);
  const request = useRef(null);

  const submit = async event => {
    event.preventDefault();
    if (lock.current) return;
    const problem = registrationProblem(form);
    if (problem) { setError(problem); return; }
    lock.current = true; setBusy(true); setError('');
    const fingerprint = JSON.stringify(form);
    // The same details keep the same key, so a repeated click is one registration.
    if (request.current?.fingerprint !== fingerprint) request.current = { fingerprint, key: crypto.randomUUID() };
    try {
      const saved = await FrontendAPI.submitClinicRegistration({ ...form, idempotencyKey: request.current.key });
      if (!saved?.reference) throw new Error('The registration could not be confirmed. Submit again.');
      setReference(saved.reference);
    } catch (cause) { setError(cause.message || 'The registration could not be sent. Check your connection and submit again.'); }
    finally { lock.current = false; setBusy(false); }
  };

  return <main id="main-content" tabIndex={-1} className="min-h-screen bg-slate-50 px-4 py-8 text-slate-900 sm:py-12 dark:bg-slate-950 dark:text-slate-100">
    <div className="mx-auto w-full max-w-2xl space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3"><BrandLogo className="w-40" />
        <Link to="/" className="inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-blue-700 dark:text-blue-300"><ArrowLeft size={16} aria-hidden="true" />Back to sign in</Link></header>
      {reference ? <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-700 dark:bg-slate-900" aria-live="polite">
        <p className="flex items-center gap-2 text-lg font-bold"><CheckCircle2 size={22} className="text-emerald-600" aria-hidden="true" />Registration sent</p>
        <p className="text-sm">Your reference is <strong className="font-mono">{reference}</strong>. Keep it in case you contact EHR Nexus.</p>
        <ol className="list-decimal space-y-1.5 pl-5 text-sm text-slate-600 dark:text-slate-300"><li>EHR Nexus checks your clinic and permit.</li><li>If approved, a private setup link is sent to the clinic administrator’s email. It expires in 48 hours.</li><li>The clinic administrator signs in and invites the doctors and secretaries. A 30-day free trial starts then.</li></ol>
        <Link to="/" className="flex min-h-11 items-center justify-center rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700">Back to sign in</Link>
      </section> : <>
        <div><h1 className="text-3xl font-bold tracking-tight">Register your clinic</h1><p className="mt-2 text-sm text-slate-600 dark:text-slate-300">EHR Nexus reviews every clinic before it can be used. No account is created until your clinic is approved.</p></div>
        <form onSubmit={submit} className="space-y-5" aria-label="Clinic registration">
          {sections.map(([title, hint, Icon, fields]) => <fieldset key={title} disabled={busy} className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-700 dark:bg-slate-900">
            <legend className="sr-only">{title}</legend>
            <div className="mb-4 flex items-start gap-3"><span aria-hidden="true" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-900/30 dark:text-blue-300"><Icon size={18} /></span>
              <div><h2 className="text-base font-semibold">{title}</h2><p className="text-xs text-slate-500 dark:text-slate-400">{hint}</p></div></div>
            <div className="grid gap-4 sm:grid-cols-2">{fields.map(([key, label, { wide, hint: note, ...props }]) => <label key={key} className={'block text-sm font-semibold' + (wide ? ' sm:col-span-2' : '')}>{label}
              <input name={key} className={input} value={form[key]} onChange={event => setForm({ ...form, [key]: event.target.value })} {...props} />
              {note && <span className="mt-1 block text-xs font-normal text-slate-500 dark:text-slate-400">{note}</span>}</label>)}</div>
          </fieldset>)}
          <label className="flex items-start gap-3 text-sm"><input type="checkbox" name="confirmed" disabled={busy} className="mt-0.5 h-5 w-5 shrink-0" checked={form.confirmed} onChange={event => setForm({ ...form, confirmed: event.target.checked })} />
            <span>I confirm that these details are true and that I am authorized to register this clinic. EHR Nexus may use them to verify the clinic and to contact me.</span></label>
          {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-900 dark:border-red-900 dark:bg-red-950 dark:text-red-200">{error}</p>}
          <button disabled={busy} className="flex min-h-12 w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 font-semibold text-white hover:bg-blue-700 disabled:opacity-60">{busy ? <><LoaderCircle size={18} className="animate-spin" aria-hidden="true" />Sending…</> : 'Submit for verification'}</button>
        </form>
      </>}
    </div>
  </main>;
}
