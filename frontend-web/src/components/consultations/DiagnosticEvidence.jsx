export default function DiagnosticEvidence({evidence}) {
  if (!evidence) return null;
  const groups = [
    {label:'Supporting findings',items:[...new Set(evidence.supporting.map(f=>f.concept))],empty:'No current supporting findings',tone:'text-emerald-700 dark:text-emerald-300'},
    {label:'Conflicting or absent findings',items:[...new Set(evidence.conflicting.map(f=>`${f.concept}${f.conflicting ? ' (conflicting statements)' : ' (documented absent)'}`))],empty:'None documented',tone:'text-amber-800 dark:text-amber-300'},
    {label:'Not documented or unresolved',items:evidence.missingFindings,empty:'All mapped findings addressed',tone:'text-slate-600 dark:text-slate-300'},
  ];
  return <div className="mt-4"><div className="grid gap-3 md:grid-cols-3">{groups.map(group=><section key={group.label} className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/40"><h4 className={`text-xs font-semibold ${group.tone}`}>{group.label}</h4>{group.items.length ? <ul className="mt-2 space-y-1 text-xs leading-5 text-slate-700 dark:text-slate-300">{group.items.map(value=><li key={value}>{value}</li>)}</ul> : <p className="mt-2 text-xs text-slate-500">{group.empty}</p>}</section>)}</div>
    <p className="mt-2 text-xs leading-5 text-slate-500 dark:text-slate-400">Missing findings are unknown. Documented absences do not exclude this condition.</p>
    <details className="mt-2 text-xs text-slate-500 dark:text-slate-400"><summary className="cursor-pointer">How this ordering score was calculated</summary><p className="mt-2 leading-5">Support {evidence.scoreBreakdown.support} − absence penalty {evidence.scoreBreakdown.absencePenalty} + history contribution {evidence.scoreBreakdown.historyBonus}. Related symptoms count as one group.</p><p className="mt-1 leading-5">{evidence.limitation}</p></details>
  </div>;
}
