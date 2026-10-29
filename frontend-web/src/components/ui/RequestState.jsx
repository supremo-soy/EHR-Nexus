export default function RequestState({ error, loading = false, onRetry }) {
  if (loading) return <p role="status" className="p-6">Loading records...</p>;
  const title = error?.status === 403 ? 'Access denied' : error?.status === 404 ? 'Record not found' :
    error?.status === 401 ? 'Your session needs attention' : navigator.onLine === false ? 'You are offline' : 'Records unavailable';
  return <section role="alert" className="p-6 rounded-xl border border-amber-300 bg-amber-50 text-slate-900 space-y-3 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100">
    <h2 className="font-bold text-lg">{title}</h2>
    <p>{error?.message || 'The request did not complete. Your records could not be loaded.'}</p>
    {/^[a-f0-9]{32}$/.test(error?.requestId || '') && <p className="text-sm break-all">Support reference: {error.requestId}</p>}
    {onRetry && <button type="button" onClick={onRetry} className="px-4 py-2 rounded-lg bg-blue-700 text-white">Retry</button>}
  </section>;
}
