/**
 * Full-screen branded loading screen, shown while the app checks the sign-in,
 * loads a page or waits for data. Matches the splash in index.html so the
 * hand-over from the static page to React does not flash.
 */
export default function AppLoader({ message = 'Loading EHR Nexus...' }) {
  return (
    <div role="status" aria-live="polite"
      className="flex min-h-screen w-full items-center justify-center bg-slate-50 dark:bg-slate-900">
      <div className="flex flex-col items-center gap-5">
        <img src="/brand/ehr-nexus-mark.png" alt="" className="h-16 w-16 animate-pulse" />
        <div className="h-10 w-10 animate-spin rounded-full border-4 border-blue-600 border-t-transparent dark:border-blue-400 dark:border-t-transparent" />
        <span className="text-sm font-medium text-slate-500 dark:text-slate-400">{message}</span>
      </div>
    </div>
  );
}
