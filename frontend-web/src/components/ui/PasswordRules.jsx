import { Check, Circle } from 'lucide-react';
import { passwordChecks } from '../../utils/passwordRules';

/** Live checklist of the password rules, shown under a new-password field. */
export default function PasswordRules({ id, password, email }) {
  return <ul id={id} aria-label="Password rules" aria-live="polite" className="mt-2 grid gap-1 text-xs sm:grid-cols-2">
    {passwordChecks(password, email).map(({ key, label, ok }) => <li key={key} className={`flex items-center gap-1.5 ${ok ? 'text-emerald-700 dark:text-emerald-300' : 'text-slate-500 dark:text-slate-400'}`}>
      {ok ? <Check size={14} aria-hidden="true" /> : <Circle size={10} aria-hidden="true" className="mx-0.5" />}
      <span>{label}<span className="sr-only">{ok ? ': met' : ': not yet met'}</span></span>
    </li>)}
  </ul>;
}
