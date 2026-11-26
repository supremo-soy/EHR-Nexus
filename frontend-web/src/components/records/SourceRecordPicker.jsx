import LoadingRows from '../ui/LoadingRows';
import { useState } from 'react';
import { Search, FileText, Stethoscope, ExternalLink } from 'lucide-react';
import { clinicToday } from '../../utils/appointmentPresentation';
import { SOURCE_RANGES, filterSources, sourceDetails, sourceTitle } from '../../utils/sourceRecords';

const control = 'w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900';

// A searchable list of records, each described well enough to tell apart.
export default function SourceRecordPicker({ rows, value, onChange, loading = false, error = '', noneLabel = '', onOpen, requestedLabel = 'Requested', emptyText }) {
  const [search, setSearch] = useState('');
  const [range, setRange] = useState('all');
  const list = rows || [];
  const shown = filterSources(list, { search, range, today: clinicToday() });
  const choose = id => () => onChange(id);
  if (loading) return <><p className="text-sm text-slate-500" role="status">Loading records…</p><LoadingRows /></>;
  if (error) return <p className="text-sm text-slate-600 dark:text-slate-300" role="status">{error}</p>;
  return <div className="space-y-3">
    {list.length > 5 && <div className="flex flex-col gap-2 sm:flex-row">
      <label className="relative min-w-0 flex-1"><span className="sr-only">Search records</span>
        <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden="true" />
        <input aria-label="Search records" className={`${control} pl-9`} value={search} onChange={event => setSearch(event.target.value)} placeholder="Test name, doctor or date" />
      </label>
      <label className="sm:w-44"><span className="sr-only">Record dates</span>
        <select aria-label="Record dates" className={control} value={range} onChange={event => setRange(event.target.value)}>
          {SOURCE_RANGES.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select>
      </label>
    </div>}
    <div role="radiogroup" aria-label="Records" className="max-h-80 space-y-2 overflow-y-auto pr-1">
      {noneLabel && <label className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 text-sm ${value === '' ? 'border-teal-500 bg-teal-50/60 dark:bg-teal-900/20' : 'border-slate-200 dark:border-slate-700'}`}>
        <input type="radio" name="source-record" value="" aria-label={noneLabel} checked={value === ''} onChange={choose('')} className="mt-1" />
        <span className="text-slate-700 dark:text-slate-200">{noneLabel}</span>
      </label>}
      {shown.map(row => {
        const title = sourceTitle(row), Icon = row.type === 'lab' ? FileText : Stethoscope;
        return <label key={row.id} className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 text-sm ${value === row.id ? 'border-teal-500 bg-teal-50/60 dark:bg-teal-900/20' : 'border-slate-200 dark:border-slate-700'}`}>
          <input type="radio" name="source-record" value={row.id} aria-label={`${title}, ${sourceDetails(row)[0]}`} checked={value === row.id} onChange={choose(row.id)} className="mt-1" />
          <Icon size={16} className="mt-0.5 shrink-0 text-slate-400" aria-hidden="true" />
          <span className="min-w-0 flex-1">
            <span className="flex flex-wrap items-center gap-2">
              <span className="break-words font-semibold text-slate-800 dark:text-slate-100">{title}</span>
              {row.requested && <span className="rounded-full bg-teal-100 px-2 py-0.5 text-[11px] font-semibold text-teal-800 dark:bg-teal-900/50 dark:text-teal-200">{requestedLabel}</span>}
            </span>
            <span className="mt-0.5 block text-xs text-slate-500 dark:text-slate-400">{sourceDetails(row).join(' · ')}</span>
            {row.fileName && <span className="mt-0.5 block break-all text-xs text-slate-400">{row.fileName}</span>}
          </span>
          {onOpen && row.fileUrl && <button type="button" onClick={event => { event.preventDefault(); onOpen(row); }} className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-xs font-semibold text-teal-700 hover:bg-teal-50 dark:text-teal-300 dark:hover:bg-teal-900/30" aria-label={`View original: ${title}`}>
            <ExternalLink size={13} aria-hidden="true" />View original
          </button>}
        </label>;
      })}
      {!shown.length && list.length > 0 && <p className="p-3 text-sm text-slate-500">No records match. Clear the search or choose another date range.</p>}
      {!list.length && emptyText && <p className="p-3 text-sm text-slate-500">{emptyText}</p>}
    </div>
    {list.length > 5 && <p className="text-xs text-slate-500">Showing {shown.length} of {list.length} records{list.length >= 100 ? ' (the 100 most recent)' : ''}.</p>}
  </div>;
}
