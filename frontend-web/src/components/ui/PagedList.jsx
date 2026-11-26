import useSteadyHeight from '../../hooks/useSteadyHeight';
import { useState } from 'react';
import { Search } from 'lucide-react';
import { RecordHeader } from './RecordRow';
import { adminButton, adminInput, adminPanel } from '../../utils/adminPresentation';

/** One searchable list shown a page at a time, so it stays the same height however many records there are. */
export default function PagedList({ label, note, rows, size = 10, searchText, placeholder, filters, empty, columns, children }) {
  const [steadyRef, steady] = useSteadyHeight();
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('');
  const [page, setPage] = useState(0);
  const needle = search.trim().toLowerCase();
  const chosen = filters?.find(item => item.value === filter);
  const found = rows.filter(row => (!chosen || chosen.matches(row)) && (!needle || searchText(row).some(value => String(value || '').toLowerCase().includes(needle))));
  const pages = Math.max(1, Math.ceil(found.length / size)), index = Math.min(page, pages - 1), first = index * size;
  return <section ref={steadyRef} style={steady} className={adminPanel + ' overflow-hidden'} aria-label={label}>
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 dark:border-slate-700"><div className="min-w-0"><h2 className="text-base font-semibold">{label}</h2>{note && <p className="text-xs text-slate-500 dark:text-slate-400">{note}</p>}</div>
      {rows.length > 0 && <div className="flex flex-wrap gap-2 max-sm:w-full sm:flex-1 sm:justify-end">
        {filters && <select aria-label={`Filter ${label.toLowerCase()}`} className={adminInput} value={filter} onChange={event => { setFilter(event.target.value); setPage(0); }}><option value="">All</option>{filters.map(item => <option key={item.value} value={item.value}>{item.label}</option>)}</select>}
        <label className="relative min-w-0 flex-1 basis-48 sm:max-w-xs"><span className="sr-only">Search {label.toLowerCase()}</span><Search size={16} aria-hidden="true" className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" /><input type="search" className={adminInput + ' w-full pl-10'} placeholder={placeholder} value={search} onChange={event => { setSearch(event.target.value); setPage(0); }} /></label></div>}</div>
    {!found.length && <p className="p-5 text-sm text-slate-500 dark:text-slate-400">{rows.length ? 'Nothing matches your search.' : empty}</p>}
    {columns && found.length > 0 && <RecordHeader columns={columns} />}
    <ul className="divide-y divide-slate-100 dark:divide-slate-700">{found.slice(first, first + size).map(children)}</ul>
    {found.length > 0 && <footer className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-3 text-xs dark:border-slate-700"><span>{first + 1}–{Math.min(first + size, found.length)} of {found.length}</span>
      {pages > 1 && <div className="flex gap-2"><button type="button" className={adminButton} disabled={!index} onClick={() => setPage(index - 1)}>Previous</button><button type="button" className={adminButton} disabled={index + 1 >= pages} onClick={() => setPage(index + 1)}>Next</button></div>}</footer>}
  </section>;
}
