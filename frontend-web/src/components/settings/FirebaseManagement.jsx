import { useState } from 'react';
import { target } from '../../services/firebaseTarget';


export default function FirebaseManagement() {
  const [busy,setBusy] = useState(false);
  const [message,setMessage] = useState('');
  if (!target?.switchable) return null;
  const from = target.config.projectId;
  const to = from === 'ehr-nexus-backup' ? 'ehr-nexus-14c3b' : 'ehr-nexus-backup';
  async function submit() {
    if (!window.confirm('Switch everyone to ' + to + '? Save open work first. Everyone will need to sign in again. No records will transfer.')) return;
    setBusy(true);
    try {
      const { BASE_URL, getAuthHeaders, checkedJson, requestJson } = await import('../../services/transport');
      const headers = await getAuthHeaders();
      headers['Content-Type'] = 'application/json';
      await checkedJson(await requestJson(BASE_URL + '/admin/firebase-switch', {
        method:'POST', headers, body:JSON.stringify({from,to})
      }));
      window.location.replace('/');
    } catch (err) {
      setMessage(err.message);
      setBusy(false);
    }
  }
  return <section className="rounded-xl border p-4 space-y-2">
    <h3 className="font-semibold">Firebase management</h3>
    <p>Active project: {from}</p>
    <button type="button" className="rounded-lg bg-blue-700 px-4 py-2 text-white" disabled={busy} onClick={submit}>Switch to {to}</button>
    <p role="status">{message}</p>
  </section>;
}
