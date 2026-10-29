import { statusLabel } from '../../utils/recordRequests';
export default function RequestHistory({ row }) {
  return <div className="space-y-4">
    {row.dueDate && <p className="text-sm text-slate-500">Target date: {row.dueDate}{row.tracking?.overdue ? ' ? Overdue' : ''}</p>}
    {row.declineReason && <p className="rounded-xl bg-red-50 p-3 text-sm text-red-800">Decline reason: {row.declineReason}</p>}
    {row.approval && <p className="rounded-xl bg-green-50 p-3 text-sm text-green-800">Reviewed and signed by {row.approval.doctorName}.</p>}
    <ol className="space-y-3 border-l-2 border-slate-200 pl-4">{(row.history || []).map((entry, index) => <li key={index} className="text-sm"><p className="font-semibold">{entry.event || statusLabel(entry.status)}</p><p className="text-xs text-slate-500">{entry.actorName || entry.role} · {new Date(entry.at).toLocaleString('en-PH', { timeZone: 'Asia/Manila' })}</p>{entry.dueDate && <p className="text-xs text-slate-500">Target date: {entry.dueDate}</p>}{entry.reason && <p className="mt-1 text-slate-600 dark:text-slate-300">{entry.reason}</p>}</li>)}</ol>
    {!row.history?.length && <p className="text-sm text-slate-500">Earlier status history was not recorded.</p>}
  </div>;
}
