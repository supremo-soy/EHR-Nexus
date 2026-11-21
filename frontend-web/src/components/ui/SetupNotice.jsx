import { ClipboardCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { missingSetup } from '../../utils/setupChecklist';

/** Tells doctors and secretaries what their account still needs; disappears once everything is saved. */
export default function SetupNotice({ onOpenSettings }) {
  const { userRole, userProfile } = useAuth();
  if (!userProfile) return null;
  const missing = missingSetup(userRole, userProfile);
  if (!missing.length) return null;
  const names = missing.map(([label]) => label);
  const list = names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names.at(-1)}` : names[0];
  const blocksSigning = userRole === 'Doctor' && missing.some(([, section]) => section === 'professional');
  return <section role="status" aria-label="Complete your setup" className="mb-4 flex flex-wrap items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 text-sm dark:border-slate-700 dark:bg-slate-800">
    <ClipboardCheck size={20} className="mt-0.5 shrink-0 text-blue-600 dark:text-blue-300" aria-hidden="true" />
    <div className="min-w-0 flex-1 basis-48">
      <p className="font-semibold">Complete your setup</p>
      <p className="mt-1 text-slate-600 dark:text-slate-300">Add your {list} in Settings.{blocksSigning ? ' Prescriptions cannot be signed until these are saved.' : ''}</p>
    </div>
    <button type="button" onClick={() => onOpenSettings?.('profile')} className="min-h-12 shrink-0 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white hover:bg-blue-700">Open Settings</button>
  </section>;
}
