import { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, FileText, LoaderCircle } from 'lucide-react';
import { FrontendAPI } from '../../services/api';

const printableLayouts = ['fits', 'compact', 'multiple'];

export function useDocumentPreview(enabled, row, statement, referredDoctor, referredSpecialty) {
  const [source, setSource] = useState(null);
  const [edits, setEdits] = useState({});
  const [result, setResult] = useState(null);
  const [attempt, setAttempt] = useState(0);
  const editFields = row.type === 'Lab Report' ? {} : { letterEdits: edits };
  const payload = enabled ? JSON.stringify({
    expectedRevision: row.revision || 0, statement, ...editFields,
    ...(row.type === 'Referral Letter' ? { referredDoctor, referredSpecialty } : {}),
  }) : '';
  const initial = !statement && !referredSpecialty && !referredDoctor && !Object.keys(edits).length;
  useEffect(() => {
    if (!payload) return;
    let active = true;
    const timer = setTimeout(async () => {
      try {
        const response = await FrontendAPI.previewRequestDraft(row.id, JSON.parse(payload));
        if (!active) return;
        const printable = printableLayouts.includes(response.layout);
        if (response.layout === 'multiple' && (row.type !== 'Lab Report' || !Number.isInteger(response.pageCount) || response.pageCount < 2)) {
          throw new Error('Could not verify the page count. Please retry.');
        }
        if (!response.fields || (printable ? !response.previewKey || !response.pdf
          : !['incomplete', 'overflow'].includes(response.layout))) throw new Error('Incomplete preview. Please retry.');
        setSource(previous => previous ?? response.fields);
        setResult({ ...response, payload });
      } catch (error) {
        if (active) setResult({ payload, error: error.message || 'Could not check page length.' });
      }
    }, initial ? 0 : 550);
    return () => { active = false; clearTimeout(timer); };
  }, [payload, row.id, row.type, attempt, initial]);
  const current = result?.payload === payload ? result : null;
  const ready = Boolean(current?.pdf && printableLayouts.includes(current.layout));
  return {
    current, ready, source, edits, setEdits,
    retry: () => { setResult(null); setAttempt(value => value + 1); },
    signing: ready ? { ...editFields, previewKey: current.previewKey } : {},
  };
}

function PdfPage({ pdf }) {
  const [url, setUrl] = useState('');
  useEffect(() => {
    const bytes = Uint8Array.from(atob(pdf), c => c.charCodeAt(0));
    const link = URL.createObjectURL(new Blob([bytes], { type: 'application/pdf' }));
    setUrl(link);
    return () => URL.revokeObjectURL(link);
  }, [pdf]);
  return url && <div>
    <iframe title="Unsigned PDF preview" src={url + '#toolbar=0&view=FitH'} className="h-[55vh] w-full rounded-lg border" />
    <a className="text-sm underline" href={url} target="_blank" rel="noopener noreferrer">Open preview in a new tab</a>
  </div>;
}

export function PageIndicator({ preview }) {
  const { current, ready, retry } = preview;
  const [open, setOpen] = useState(false);
  const overflow = current?.layout === 'overflow';
  const multiple = current?.layout === 'multiple';
  const compact = current?.layout === 'compact';
  const incomplete = current?.layout === 'incomplete';
  const problem = incomplete || overflow || current?.error;
  const Icon = !current ? LoaderCircle : problem ? AlertCircle : CheckCircle2;
  const message = !current ? 'Checking page length\u2026' : current.error || (incomplete
    ? current.message || 'Complete the required fields to check the page length.' : overflow
    ? 'Exceeds one page. Shorten the text to sign.'
    : multiple ? `Multiple pages required \u00b7 ${current.pageCount} pages`
    : compact ? 'Fits on one page \u00b7 Compact formatting' : 'Fits on one page');
  return <>
    <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3 text-sm shadow-sm dark:border-slate-600 dark:bg-slate-800">
      <div role="status" aria-live="polite" className="flex flex-1 items-center gap-2 font-semibold">
        <Icon size={18} aria-hidden="true" className={current ? 'shrink-0' : 'shrink-0 animate-spin'}
          stroke={!current ? 'currentColor' : problem ? '#dc2626' : multiple ? '#2563eb' : compact ? '#b45309' : '#047857'} />
        {message}
      </div>
      {current?.error && <button type="button" className="underline" onClick={retry}>Retry</button>}
      {ready && <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className="flex items-center gap-1 font-semibold text-primary"><FileText size={16} />{open ? 'Hide preview' : 'Preview PDF'}</button>}
    </div>
    {open && ready && <PdfPage pdf={current.pdf} />}
  </>;
}

export function LetterFields({ preview, referral, input }) {
  const { source, edits, setEdits } = preview;
  if (!source) return null;
  return <>
    <p className="text-sm text-slate-600 dark:text-slate-300">Edits apply only to this document. The original consultation stays unchanged.</p>
    {Object.entries(referral ? { complaints: 'Reason for referral' } : { complaints: 'Complaints', diagnosis: 'Diagnosis' }).map(([field, label]) =>
      <label key={field} className="block text-sm font-semibold">{label}
        <textarea aria-label={label} className={input + ' font-normal'} rows={field === 'complaints' ? 5 : 2}
          required={Boolean(source[field]?.trim())} maxLength={20000} value={edits[field] ?? source[field] ?? ''}
          onChange={event => setEdits({ ...edits, [field]: event.target.value })} />
      </label>)}
  </>;
}
