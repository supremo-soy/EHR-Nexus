import { useEffect, useState } from 'react';
import { CalendarClock } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { dayText } from '../../utils/subscriptions';

/** Tells doctors and secretaries when their clinic's subscription ended, and what still works. Silent when it cannot be read. */
export default function SubscriptionNotice() {
  const { currentUser } = useAuth();
  const uid = currentUser?.uid;
  const [rows, setRows] = useState([]);
  useEffect(() => {
    let live = true;
    if (uid) Promise.resolve(FrontendAPI.getClinicSubscriptionNotices?.()).then(data => { if (live) setRows(Array.isArray(data) ? data : []); }).catch(() => { if (live) setRows([]); });
    return () => { live = false; };
  }, [uid]);
  if (!rows.length) return null;
  return <section role="status" aria-label="Clinic subscription" className="mb-4 space-y-2 rounded-xl border border-slate-200 bg-white p-4 text-sm dark:border-slate-700 dark:bg-slate-800">{rows.map(row => <p key={row.clinicName} className="flex items-start gap-3"><CalendarClock size={20} className="mt-0.5 shrink-0 text-blue-600 dark:text-blue-300" aria-hidden="true" /><span><strong>{row.clinicName}</strong>{row.status === 'grace'
    ? <>: the subscription ended. Everything works until {dayText(row.readOnlyOn)}. Ask your clinic administrator to renew.</>
    : <> is read-only. You can view records and finish open consultations, but not start new work. Ask your clinic administrator to renew.</>}</span></p>)}</section>;
}
