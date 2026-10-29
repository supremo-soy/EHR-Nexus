import { useState } from 'react';
import { AlertCircle, ArrowLeft, RefreshCw, Save } from 'lucide-react';
import { pageRecoveryCopy, reloadCurrentPage } from '../../utils/pageRecovery';

export default function PageRecovery({ error, fullPage = false, onReload = reloadCurrentPage, onReturn,
  returnLabel = 'Return home', hasUnsavedEdits = false, saveDraft, canSave = false, draftSaving = false }) {
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const copy = pageRecoveryCopy(error);
  const saveAndReload = async () => {
    setSaving(true); setSaveError(null);
    try {
      const result = await saveDraft();
      if (result?.isCurrent === false) throw new Error('New edits arrived while saving. Save again before reloading.');
      onReload();
    } catch (cause) { setSaveError(cause.message || 'The draft could not be saved. Keep this workspace open and try again.'); }
    finally { setSaving(false); }
  };
  return <div className={`${fullPage ? 'min-h-dvh flex items-center justify-center bg-slate-50 dark:bg-slate-900 p-6' : 'py-8 sm:py-14'}`}>
    <section role="alert" className="mx-auto w-full max-w-xl rounded-2xl border border-slate-200 bg-white p-6 sm:p-8 shadow-xs dark:border-slate-700 dark:bg-slate-800">
      <div className="mb-5 inline-flex rounded-2xl bg-blue-50 p-3 text-primary dark:bg-blue-950/50"><AlertCircle size={28} aria-hidden="true" /></div>
      <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">{copy.title}</h1>
      <p className="mt-3 text-sm leading-relaxed text-slate-500 dark:text-slate-400">{copy.message}</p>
      {hasUnsavedEdits && <p className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm leading-relaxed text-amber-900 dark:border-amber-800 dark:bg-amber-950/30 dark:text-amber-200">Your unsaved notes are still in this workspace. Save the draft before reloading, or return to clinical notes to review them.</p>}
      {saveError && <p className="mt-4 text-sm text-red-700 dark:text-red-300">{saveError}</p>}
      <div className="mt-6 flex flex-wrap gap-3">
        {hasUnsavedEdits ? <button type="button" disabled={!canSave || saving || draftSaving} onClick={saveAndReload} className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50"><Save size={16} />{saving || draftSaving ? 'Saving draft...' : 'Save draft and reload'}</button>
          : <button type="button" onClick={onReload} className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"><RefreshCw size={16} />Reload page</button>}
        {onReturn ? <button type="button" disabled={saving} onClick={onReturn} className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-600 dark:text-slate-300 dark:hover:bg-slate-700"><ArrowLeft size={16} />{returnLabel}</button>
          : <a href="/" className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-600 dark:border-slate-600 dark:text-slate-300"><ArrowLeft size={16} />Return home</a>}
      </div>
    </section>
  </div>;
}
