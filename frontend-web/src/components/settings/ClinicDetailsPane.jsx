import LoadingRows from '../ui/LoadingRows';
import { useEffect, useState } from 'react';
import { Building2, Mail, MapPin, Phone } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { quietButton, settingButton, settingInput } from './CommonSettingsPanes';

export default function ClinicDetailsPane() {
  const [clinics, setClinics] = useState(null);
  const [selected, setSelected] = useState('');
  const [draft, setDraft] = useState({ address: '', phone: '', email: '' });
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let live = true;
    FrontendAPI.getClinicDetails().then(rows => { if (live) { setClinics(rows); setSelected(rows[0]?.id || ''); } }).catch(() => { if (live) { setClinics([]); setMessage('Clinic details could not be loaded. Close settings and try again.'); } });
    return () => { live = false; };
  }, []);
  const clinic = clinics?.find(item => item.id === selected);
  useEffect(() => { setDraft({ address: clinic?.address || '', phone: clinic?.phone || '', email: clinic?.email || '' }); }, [clinic]);
  const save = async event => {
    event.preventDefault(); if (busy || !clinic?.canEdit) return;
    if (!draft.phone.trim() && !draft.email.trim()) { setMessage('Enter a clinic phone number or email address.'); return; }
    setBusy(true); setMessage('');
    try { setClinics(await FrontendAPI.saveClinicDetails(clinic.id, { ...draft, expectedRevision: clinic.revision })); setMessage('Clinic details saved.'); }
    catch (error) { setMessage(error.message || 'Unable to save clinic details. Reload and try again.'); }
    finally { setBusy(false); }
  };
  if (!clinics) return <><p role="status">Loading clinic details…</p><LoadingRows /></>;
  return <div className="space-y-4"><div><h4 className="flex items-center gap-2 text-sm font-semibold"><Building2 size={17} className="text-blue-600 dark:text-blue-300" aria-hidden="true" />Clinic details</h4><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Shown on the letterhead of new prescriptions and clinic documents.</p></div>
    {message && <p role="status" className="text-sm">{message}</p>}
    {!clinics.length ? <p className="text-sm text-slate-500">No registered clinic is linked to your account.</p> : <>
      {clinics.length > 1 && <label className="block text-sm font-medium">Clinic<select className={settingInput} value={selected} onChange={e => setSelected(e.target.value)}>{clinics.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>}
      {clinic && <form className="space-y-4" onSubmit={save}><p className="font-semibold">{clinic.name}</p>{!clinic.canEdit && <p className="text-xs text-slate-500">The clinic administrator edits these details.</p>}
        <label className="block text-sm font-medium"><span className="flex items-center gap-1.5"><MapPin size={14} aria-hidden="true" />Address</span><input className={settingInput} required maxLength={250} disabled={!clinic.canEdit || busy} value={draft.address} onChange={e => setDraft({ ...draft, address: e.target.value })} /></label>
        <div className="grid gap-4 sm:grid-cols-2"><label className="block text-sm font-medium"><span className="flex items-center gap-1.5"><Phone size={14} aria-hidden="true" />Phone number</span><input className={settingInput} type="tel" inputMode="tel" autoComplete="tel" maxLength={60} placeholder="e.g. 0917 123 4567" disabled={!clinic.canEdit || busy} value={draft.phone} onChange={e => setDraft({ ...draft, phone: e.target.value })} /></label>
        <label className="block text-sm font-medium"><span className="flex items-center gap-1.5"><Mail size={14} aria-hidden="true" />Email address</span><input className={settingInput} type="email" autoComplete="email" maxLength={120} placeholder="clinic@example.com" disabled={!clinic.canEdit || busy} value={draft.email} onChange={e => setDraft({ ...draft, email: e.target.value })} /></label></div>
        <p className="text-xs text-slate-500 dark:text-slate-400">Enter at least a phone number or an email address.</p>
        {clinic.canEdit && <button className={busy ? quietButton : settingButton} type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save clinic details'}</button>}
      </form>}
    </>}
  </div>;
}
