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
        <div className="relative flex h-24 w-24 items-center justify-center">
          <div className="absolute inset-0 animate-spin rounded-full border-4 border-slate-200 border-t-blue-600 dark:border-slate-700 dark:border-t-blue-400 motion-reduce:animate-none" />
          <img src="/brand/ehr-nexus-mark.png" alt="" className="h-12 w-12 object-contain" />
        </div>
        <span className="text-sm font-medium text-slate-500 dark:text-slate-400">{message}</span>
      </div>
    </div>
  );
}
