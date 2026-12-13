/**
 * The shape of an EHR Nexus page (sidebar, top bar, summary cards, list), shown while a returning
 * user's sign-in is confirmed or a page loads, so the screen looks like the app instead of a spinner.
 */
import LoadingRows from './LoadingRows';

const bar = 'animate-pulse rounded-md bg-slate-200 dark:bg-slate-700 motion-reduce:animate-none';

/** Content area only (inside a portal layout that is already shown). */
export function ContentSkeleton({ label = 'Loading page…' }) {
  return <div role="status" aria-live="polite" className="space-y-6 p-1">
    <span className="sr-only">{label}</span>
    <div aria-hidden="true" className="space-y-2"><div className={bar + ' h-3 w-28'} /><div className={bar + ' h-7 w-64 max-w-full'} /></div>
    <div aria-hidden="true" className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {[0, 1, 2, 3].map(i => <div key={i} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
        <div className={bar + ' h-3 w-20'} /><div className={bar + ' h-7 w-12'} /></div>)}
    </div>
    <div className="rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800"><LoadingRows rows={5} /></div>
  </div>;
}

/** The whole app frame: sidebar on larger screens, top bar and content. */
export default function AppSkeleton() {
  return <div className="flex min-h-screen w-full bg-slate-50 dark:bg-slate-900">
    <aside aria-hidden="true" className="hidden w-72 shrink-0 flex-col gap-3 border-r border-slate-100 bg-white p-6 lg:flex dark:border-slate-700 dark:bg-slate-800">
      <img src="/brand/ehr-nexus-mark.png" alt="" className="mb-6 h-10 w-10 object-contain" />
      {[0, 1, 2, 3, 4, 5].map(i => <div key={i} className="flex items-center gap-3 py-2"><div className={bar + ' h-5 w-5'} /><div className={bar + ' h-4 w-32'} /></div>)}
    </aside>
    <div className="flex min-w-0 flex-1 flex-col">
      <header aria-hidden="true" className="flex h-16 items-center justify-between border-b border-slate-100 bg-white px-4 sm:h-20 sm:px-6 dark:border-slate-700 dark:bg-slate-800">
        <img src="/brand/ehr-nexus-mark.png" alt="" className="h-8 w-8 object-contain lg:hidden" />
        <div className="ml-auto flex items-center gap-3"><div className={bar + ' h-9 w-9 rounded-full'} /><div className={bar + ' hidden h-4 w-32 sm:block'} /></div>
      </header>
      <main className="flex-1 p-4 sm:p-6"><ContentSkeleton label="Opening EHR Nexus…" /></main>
    </div>
  </div>;
}
