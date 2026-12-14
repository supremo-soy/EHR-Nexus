import { Link } from 'react-router-dom';
import { Monitor } from 'lucide-react';

/**
 * Shown in the Android app in place of work that is done on a computer: diagnosing, AI diagnostic
 * support, checking lab reports and signing documents. The phone app is for checking schedules, records and orders.
 */
export default function ComputerOnly({ title = 'Open this on a computer', back = '/dashboard' }) {
  return <section aria-labelledby="computer-only-title" className="mx-auto mt-8 max-w-md rounded-2xl border border-slate-200 bg-white p-6 text-center dark:border-slate-700 dark:bg-slate-800">
    <Monitor size={32} aria-hidden="true" className="mx-auto text-blue-600 dark:text-blue-300" />
    <h1 id="computer-only-title" className="mt-4 text-lg font-semibold">{title}</h1>
    <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">Consultations, diagnosis, AI diagnostic support, lab report checking and document signing are done on a computer, where the full record and the original documents fit on screen. Open {typeof window === 'undefined' ? 'EHR Nexus' : window.location.host} on a computer to continue.</p>
    <Link to={back} className="mt-5 inline-flex min-h-11 items-center justify-center rounded-xl bg-blue-600 px-5 text-sm font-semibold text-white hover:bg-blue-700">Back</Link>
  </section>;
}
