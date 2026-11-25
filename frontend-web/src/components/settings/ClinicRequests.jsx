import { Building2 } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import useClinicLoad from '../../hooks/useClinicLoad';

const button = 'inline-flex min-h-11 items-center justify-center rounded-xl px-4 text-sm font-semibold disabled:opacity-50';

/** Clinics that asked this doctor to join. Nothing changes until the doctor accepts. */
export default function ClinicRequests() {
  const { data, busy, error, notice, perform } = useClinicLoad(async () => {
    const rows = await FrontendAPI.getClinicRequests();
    return Array.isArray(rows) ? rows : [];
  });
  if (!data?.length && !notice && !(error && data)) return null;
  const answer = (row, action) => perform(() => FrontendAPI.answerClinicRequest(row.id, { action, expectedRevision: row.revision }),
    action === 'accept' ? `You joined ${row.clinicName}. Sign in again to see it everywhere.` : `You declined ${row.clinicName}.`);
  return <section aria-label="Clinic requests" className="space-y-3 rounded-2xl border border-blue-200 bg-blue-50 p-5 text-sm text-blue-950 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-100">
    {error && <p role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {(data || []).map(row => <div key={row.id} className="flex flex-wrap items-center justify-between gap-3"><p className="flex min-w-0 items-center gap-2"><Building2 size={17} className="shrink-0" aria-hidden="true" /><span><strong>{row.clinicName}</strong> asked you to join as a doctor.</span></p>
      <div className="flex gap-2"><button type="button" disabled={busy} className={button + ' bg-blue-600 text-white hover:bg-blue-700'} onClick={() => answer(row, 'accept')}>Accept</button><button type="button" disabled={busy} className={button + ' border border-blue-300 dark:border-blue-700'} onClick={() => answer(row, 'decline')}>Decline</button></div></div>)}
  </section>;
}
