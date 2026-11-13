import { useEffect, useState } from 'react';
import { FrontendAPI } from '../../services/api';
import { quietButton, settingButton, settingInput } from './CommonSettingsPanes';

export default function ClinicDetailsPane() {
  const [clinics, setClinics] = useState(null);
  const [selected, setSelected] = useState('');
  const [draft, setDraft] = useState({ address: '', contact: '' });
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let live = true;
    FrontendAPI.getClinicDetails().then(rows => { if (live) { setClinics(rows); setSelected(rows[0]?.id || ''); } }).catch(() => { if (live) { setClinics([]); setMessage('Clinic details could not be loaded. Close settings and try again.'); } });
    return () => { live = false; };
  }, []);
  const clinic = clinics?.find(item => item.id === selected);
  useEffect(() => { setDraft({ address: clinic?.address || '', contact: clinic?.contact || '' }); }, [clinic]);
  const save = async event => {
    event.preventDefault(); if (busy || !clinic?.canEdit) return;
    setBusy(true); setMessage('');
    try { setClinics(await FrontendAPI.saveClinicDetails(clinic.id, { ...draft, expectedRevision: clinic.revision })); setMessage('Clinic details saved.'); }
    catch (error) { setMessage(error.message || 'Unable to save clinic details. Reload and try again.'); }
    finally { setBusy(false); }
  };
  if (!clinics) return <p role="status">Loading clinic details…</p>;
  return <div className="space-y-4"><h4 className="font-semibold">Clinic details</h4>
    {message && <p role="status" className="text-sm">{message}</p>}
    {!clinics.length ? <p className="text-sm text-slate-500">No registered clinic is linked to your account.</p> : <>
      {clinics.length > 1 && <label className="block text-sm font-medium">Clinic<select className={settingInput} value={selected} onChange={e => setSelected(e.target.value)}>{clinics.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>}
      {clinic && <form className="space-y-4" onSubmit={save}><p className="font-semibold">{clinic.name}</p><p className="text-xs text-slate-500">{clinic.canEdit ? 'Update the clinic details used on new prescriptions.' : 'Only the assigned clinic administrator can edit these details.'}</p>
        <label className="block text-sm font-medium">Address<input className={settingInput} required maxLength={250} disabled={!clinic.canEdit || busy} value={draft.address} onChange={e => setDraft({ ...draft, address: e.target.value })} /></label>
        <label className="block text-sm font-medium">Contact details<input className={settingInput} required maxLength={100} disabled={!clinic.canEdit || busy} value={draft.contact} onChange={e => setDraft({ ...draft, contact: e.target.value })} /></label>
        {clinic.canEdit && <button className={busy ? quietButton : settingButton} type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save clinic details'}</button>}
      </form>}
    </>}
  </div>;
}
