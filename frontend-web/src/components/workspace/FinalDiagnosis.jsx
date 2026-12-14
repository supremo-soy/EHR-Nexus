import { useEffect, useId, useState } from 'react';
import { ChevronDown, History, Plus, Search, X } from 'lucide-react';
import { NOT_LISTED_REMINDER, suggestionNote, isExtraSuggestion } from '../../utils/diagnosticSuggestions';
import { FrontendAPI } from '../../services/api';
import { finalizedDiagnosisRecords } from '../../utils/patientDiagnoses';
import { alreadyEntered, suggestionTitle, diagnosisIssue, diagnosisRows, restoreDiagnosis, emptyDiagnosis, searchCodes, updateDiagnoses } from '../../utils/diagnosisEntries';

let pending;
function loadCatalog() {
  pending ??= fetch('/icd/who-2026-01.json').then(response => {
    if (!response.ok) throw new Error();
    return response.json();
  }).then(data => {
    const index = {};
    for (const version of ['10', '11']) {
      index[version] = Object.entries(data[version]).map(([code, [title]]) => ({
        code, title, key: code.toLowerCase(), name: title.toLowerCase(),
      }));
    }
    return { data, index };
  }).catch(error => { pending = undefined; throw error; });
  return pending;
}

const field = 'mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm font-normal dark:border-slate-600 dark:bg-slate-900 focus:ring-2 focus:ring-blue-500';
const action = 'inline-flex min-h-10 items-center gap-1.5 text-sm font-semibold text-blue-700 dark:text-blue-300';

function DiagnosisRow({ row, catalog, change, remove, number, label }) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [compare, setCompare] = useState(false);
  const matches = open && catalog ? searchCodes(catalog.index[row.version], row.title) : [];
  const other = row.version === '10' ? '11' : '10';
  const related = catalog?.data[row.version][row.code]?.[1];
  const choose = item => {
    change({ title: item.title, code: item.code, needsCode: false });
    setOpen(false); setActive(-1); setCompare(false);
  };
  return <div className="space-y-3 border-t border-slate-200 py-4 dark:border-slate-700">
    <div className="flex items-center justify-between gap-2">
      <span className="text-sm font-semibold">{row.role === 'Comorbidity' ? row.role : row.role + ' diagnosis'}{!number && ' *'}</span>
      {number > 0 && <button type="button" onClick={remove} aria-label={'Remove diagnosis ' + (number + 1)} className="flex items-center gap-1 p-1 text-xs"><X size={15}/> Remove</button>}
    </div>
    <div className="grid gap-3 sm:grid-cols-[8rem_minmax(0,1fr)]">
      <label className="text-xs font-medium">Code system
        <select className={field} value={row.version} onChange={e => {
          change({ version: e.target.value, code: '', needsCode: Boolean(row.code || row.needsCode) }); setActive(-1); setCompare(false); setOpen(false);
        }}><option value="10">ICD-10</option><option value="11">ICD-11</option></select>
      </label>
      <div className="min-w-0" onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}>
        <label htmlFor={id} className="block text-xs font-medium">Condition or code</label>
        <div className="relative">
          <Search size={16} className="pointer-events-none absolute left-3 top-5 text-slate-500"/>
          <input id={id} role="combobox" aria-label={number ? row.role + ' ' + (number + 1) : label} name={number ? undefined : 'finalDiagnosis'}
            autoComplete="off" aria-expanded={!!matches.length} aria-autocomplete="list" aria-controls={matches.length ? id+'-options' : undefined}
            aria-activedescendant={matches[active] ? id+'-'+active : undefined} className={field+' pl-9'}
            value={row.title} placeholder="Search or enter a diagnosis" onFocus={() => { setOpen(!row.code); setActive(-1); }}
            onChange={e => { change({ title: e.target.value, code: '' }); setActive(-1); setOpen(true); setCompare(false); }}
            onKeyDown={e => {
              if (e.key === 'Escape') { setOpen(false); setActive(-1); }
              if (e.key === 'Enter' && matches[active]) { e.preventDefault(); choose(matches[active]); }
              if (['ArrowDown','ArrowUp'].includes(e.key) && matches.length) {
                e.preventDefault();
                const next = (active + (e.key === 'ArrowDown' ? 1 : -1) + matches.length) % matches.length;
                setActive(next); document.getElementById(id+'-'+next)?.scrollIntoView?.({ block:'nearest' });
              }
            }}/>
        </div>
        {matches.length > 0 && <ul id={id+'-options'} role="listbox" aria-label={'ICD-'+row.version+' matches'} className="mt-1 max-h-56 overflow-y-auto rounded-lg border border-slate-200 dark:border-slate-600">
          {matches.map((item,i) => <li key={item.code} id={id+'-'+i} role="option" aria-selected={i===active}
            onMouseDown={e => e.preventDefault()} onClick={() => choose(item)}
            className="flex cursor-pointer items-start gap-3 px-3 py-2 text-sm hover:bg-slate-100 aria-selected:bg-blue-50 dark:hover:bg-slate-700 dark:aria-selected:bg-slate-700">
            <strong className="min-w-16 text-blue-700 dark:text-blue-300">{item.code}</strong>{item.title}
          </li>)}
        </ul>}
        {row.needsCode && <div role="alert" className="mt-1 text-sm">
          Select an ICD-{row.version} code or{' '}
          <button type="button" className={action} onClick={() => change({ needsCode: false })}>Use free text</button>
        </div>}
        {!row.needsCode && !row.code && row.title.trim() && <p className="mt-1 text-xs text-slate-500">{open && catalog && !matches.length ? 'No match. ' : ''}Saved as free text unless you select a code.</p>}
      </div>
    </div>
    <div className="flex flex-wrap items-end gap-4">
      <label className="min-w-40 flex-1 text-xs font-medium">Diagnostic certainty
        <select className={field} value={row.certainty} onChange={e => change({ certainty:e.target.value })}>
          <option value="">Not specified</option>
          {['Confirmed','Provisional','Suspected','Differential diagnosis'].map(value => <option key={value}>{value}</option>)}
        </select>
      </label>
      {row.code && <span className="rounded-lg bg-slate-100 px-3 py-3 text-sm font-semibold dark:bg-slate-700">ICD-{row.version} · {row.code}</span>}
      {related && <button type="button" className={action} aria-expanded={compare} onClick={() => setCompare(!compare)}>Compare ICD-{other}<ChevronDown size={15}/></button>}
    </div>
    {row.code && row.title.length > 48 && <p className="break-words text-sm">{row.title}</p>}
    {compare && related && <p className="rounded-lg border p-3 text-sm"><strong>ICD-{other} · {related}</strong> {catalog.data[other][related][0]}<span className="mt-1 block text-xs">WHO comparison only. Verify the coding criteria before selecting a code in another system.</span></p>}
  </div>;
}

function PreviousDiagnoses({ patientId }) {
  const [open,setOpen] = useState(false);
  const [visits,setVisits] = useState();
  useEffect(() => {
    if (!open || !patientId) return;
    let active = true;
    setVisits(undefined);
    FrontendAPI.getConsultations(patientId).then(rows => {
      if (active) setVisits(finalizedDiagnosisRecords(rows));
    }).catch(() => { if (active) setVisits(null); });
    return () => { active = false; };
  }, [open, patientId]);
  return <div className="mt-3 border-t border-slate-200 pt-2 dark:border-slate-700">
    <button type="button" className={action} aria-expanded={open} onClick={() => setOpen(!open)}><History size={16}/> Previous diagnoses <ChevronDown size={15}/></button>
    {open && <div className="max-h-60 overflow-auto text-sm">
      {visits === undefined ? 'Loading signed visits…' : visits === null ? 'History unavailable. Close and reopen to retry.' : !visits.length ? 'No previous signed diagnoses.' :
        visits.map(visit => <div key={visit.key} className="border-t py-3"><div className="text-xs text-slate-500">{[visit.day, visit.doctor].filter(Boolean).join(' \u00b7 ')}</div>
          <p className="whitespace-pre-wrap break-words">{visit.diagnosis}</p>
          {visit.updates.map((update,i) => <p key={i} className="break-words">Addendum · {update.text}</p>)}</div>)}
    </div>}
  </div>;
}

function currentMatches(aiData, patientId, data) {
  if (!patientId || !data.diagnosticInputVersion || aiData?.patientId !== patientId ||
      aiData.inputVersion !== data.diagnosticInputVersion ||
      aiData.reviewSignature !== JSON.stringify(data.diagnosticSupport?.reviewIds || [])) return [];
  return aiData.correlations.filter(item => item.rankingScore != null && suggestionTitle(item.condition) &&
    !aiData.dismissed?.includes(item.predictionId || item.condition));
}

function SuggestedDiagnoses({ aiData, patientId, formData, rows, setFormData }) {
  const items = currentMatches(aiData, patientId, formData);
  if (!items.length) return null;
  const add = item => setFormData(previous => {
    const entries = diagnosisRows(previous);
    if (previous.completionCommand || !currentMatches(aiData, patientId, previous).includes(item) ||
        alreadyEntered(entries, item)) return previous;
    const index = entries.findIndex(row => !row.title.trim() && !row.needsCode && !row.certainty && row.role !== 'Comorbidity');
    const next = [...entries];
    const row = index < 0 ? emptyDiagnosis('Secondary') : entries[index];
    next[index < 0 ? entries.length : index] = { ...row, title: suggestionTitle(item.condition), code: '', certainty: 'Differential diagnosis' };
    return updateDiagnoses(previous, next);
  });
  return <details className="mb-3 rounded-xl border border-slate-200 p-3 text-sm dark:border-slate-700">
    <summary className="cursor-pointer font-semibold">AI suggestions for review ({items.length})</summary>
    <p className="my-2 text-xs leading-5">From AI Support for this visit. Review the findings and select any ICD code yourself. {NOT_LISTED_REMINDER}</p>
    {items.map(item => {
      const added = alreadyEntered(rows, item);
      return <div key={item.predictionId || item.condition} className="flex flex-wrap items-center justify-between gap-2 border-t py-2 dark:border-slate-700">
        <div className="min-w-0 flex-1 basis-52 break-words">
          <strong>{isExtraSuggestion(item) && 'Also review: '}{suggestionTitle(item.condition)}</strong>
          {suggestionNote(item) && <p className="text-xs font-semibold">{suggestionNote(item)}</p>}
          {item.matches?.length > 0 && <p className="text-xs">Matched findings: {item.matches.join(', ')}</p>}
        </div>
        <button type="button" disabled={added} className={action+' disabled:text-slate-500'} onClick={() => add(item)}>
          {added ? 'Already entered' : 'Add as differential'}
        </button>
      </div>;
    })}
  </details>;
}

export default function FinalDiagnosis({ aiData, patientId, formData, setFormData, label='Final diagnosis' }) {
  const [catalog,setCatalog] = useState();
  const [attempt,retry] = useState(0);
  useEffect(() => {
    let active = true;
    loadCatalog().then(data => { if (active) setCatalog(data); }).catch(() => { if (active) setCatalog(null); });
    return () => { active=false; };
  }, [attempt]);
  const { rows, remarks } = restoreDiagnosis(formData);
  const issue = diagnosisIssue(rows);
  const update = transform => setFormData(previous => updateDiagnoses(previous, transform(diagnosisRows(previous))));
  return <section className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-6 dark:border-slate-700 dark:bg-slate-800">
    <h2 className="text-lg font-bold">Final Diagnosis</h2>
    <p className="mb-4 mt-1 text-sm text-slate-500">Select a code or enter your own wording. Certainty is recorded separately for each condition.</p>
    <SuggestedDiagnoses aiData={aiData} patientId={patientId} formData={formData} rows={rows} setFormData={setFormData}/>
    {catalog === null && <p role="alert" className="text-sm">Code search unavailable. Manual entry is available. <button type="button" className={action} onClick={() => retry(attempt+1)}>Retry</button></p>}
    {catalog === undefined && <p role="status" className="text-xs">Loading code reference…</p>}
    {rows.map((row,i) => <DiagnosisRow key={i} row={row} number={i} catalog={catalog} label={label}
      change={patch => update(items => items.map((entry,j) => i === j ? {...entry,...patch} : entry))}
      remove={() => update(items => items.filter((_,j) => i !== j))}/>)}
    <div className="flex flex-wrap gap-x-5">
      {['Secondary','Comorbidity'].map(role => <button type="button" key={role} className={action}
        onClick={() => update(items => [...items, emptyDiagnosis(role)])}><Plus size={16}/> Add {role === 'Secondary' ? 'secondary diagnosis' : 'comorbidity'}</button>)}
    </div>
    {issue && rows.length > 1 && <p role="alert" className="text-sm text-red-700">{issue}</p>}
    <label className="mt-3 block text-xs font-medium">Diagnostic remarks (optional)
      <textarea className={field} rows={2} placeholder="Details to include in the diagnosis record" value={remarks}
        onChange={e => { const value=e.target.value; setFormData(previous => updateDiagnoses(previous, diagnosisRows(previous), value)); }}/>
    </label>
    {patientId && <PreviousDiagnoses key={patientId} patientId={patientId}/>}
    <p className="mt-2 text-xs text-slate-500">WHO ICD-10 mapping tables and ICD-11 MMS · 2026-01 · <a className="underline" href="https://icd.who.int/docs/icd-api/license/" target="_blank" rel="noreferrer">CC BY-ND 3.0 IGO</a></p>
  </section>;
}
