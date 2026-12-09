import { useId } from 'react';

export default function ScreenTimeoutSetting({ value, busy, onChange }) {
  const id = useId();
  return <section className="space-y-3 rounded-xl border border-slate-200 p-4 dark:border-slate-700">
    <label htmlFor={id} className="block text-sm font-semibold">Screen timeout</label>
    <p id={`${id}-help`} className="text-xs leading-5 text-slate-500 dark:text-slate-400">Choose when inactivity locks this screen. A warning appears one minute beforehand. Confirm your password to unlock; unsaved work stays open.</p>
    <select id={id} value={value} disabled={busy} onChange={event => onChange(Number(event.target.value))} aria-describedby={`${id}-help ${id}-limits`} className="min-h-11 w-full rounded-xl border border-slate-300 bg-white px-3 text-sm dark:border-slate-600 dark:bg-slate-900">
      {[5, 10, 15, 30, 60].map(minutes => <option key={minutes} value={minutes} disabled={minutes > 15}>{minutes} minutes{minutes > 15 ? ' — unavailable: server limit is 15 minutes' : minutes === 15 ? ' (default)' : ''}</option>)}
      <option value={0}>Disable screen and server session timeouts</option>
    </select>
    <p id={`${id}-limits`} className="text-xs leading-5 text-slate-600 dark:text-slate-300">Timed choices keep a 15-minute server idle limit and an eight-hour sign-in limit. Turning this off removes both time limits for your active sessions. Sign-out, revoked access and password confirmation for sensitive actions still apply. Choose a timed option to restore automatic expiration.</p>
    <p className="text-xs text-slate-500 dark:text-slate-400">Changes save to your account and apply to your open browser tabs once confirmed.</p>
  </section>;
}
