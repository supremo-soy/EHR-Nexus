export default function DiagnosticEvidence({evidence}) {
  if (!evidence) return null;
  const groups = [
    {label:'Supporting findings',items:[...new Set(evidence.supporting.map(f=>f.concept))],empty:'No current supporting findings',tone:'text-emerald-700 dark:text-emerald-300'},
    {label:'Conflicting or absent findings',items:[...new Set(evidence.conflicting.map(f=>`${f.concept}${f.conflicting ? ' (conflicting statements)' : ' (documented absent)'}`))],empty:'None documented',tone:'text-slate-800 dark:text-slate-300'},
    ...(evidence.unexplainedFindings?.length ? [{label:'Not explained by this condition',items:evidence.unexplainedFindings,empty:'',tone:'text-slate-800 dark:text-slate-300'}] : []),
    {label:'Not documented or unresolved',items:evidence.missingFindings,empty:'All mapped findings addressed',tone:'text-slate-600 dark:text-slate-300'},
  ];
  return <div className="mt-4"><div className={`grid gap-3 ${groups.length > 3 ? 'md:grid-cols-2 lg:grid-cols-4' : 'md:grid-cols-3'}`}>{groups.map(group=><section key={group.label} className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/40"><h4 className={`text-xs font-semibold ${group.tone}`}>{group.label}</h4>{group.items.length ? <ul className="mt-2 space-y-1 text-xs leading-5 text-slate-700 dark:text-slate-300">{group.items.map(value=><li key={value}>{value}</li>)}</ul> : <p className="mt-2 text-xs text-slate-500">{group.empty}</p>}</section>)}</div>
    <p className="mt-2 text-xs leading-5 text-slate-500 dark:text-slate-400">Missing findings are unknown. Documented absences do not exclude this condition.</p>
    <details className="mt-2 text-xs text-slate-500 dark:text-slate-400"><summary className="cursor-pointer">How suggestions are ranked</summary><p className="mt-2 leading-5">The engine weighs findings from this visit’s notes, vital signs, recorded history and recent verified lab results. Each finding counts by how strongly it points to a condition, based on clinical descriptions, guidelines and DDXPlus case data. Findings recorded as absent and normal results count against a condition; findings that are not mentioned are treated as unknown. Its knowledge base is pending physician review.</p><p className="mt-1 leading-5">{evidence.limitation}</p></details>
  </div>;
}
