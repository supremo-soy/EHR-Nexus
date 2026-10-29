import { CheckCircle2, ReceiptText } from 'lucide-react';
import { consultationMoney } from '../../utils/appointmentPayments';
import { refundLabels } from '../../utils/paymentOperations';

function verifiedDate(value) {
  if (!value || !Number.isFinite(Date.parse(value))) return '';
  return new Intl.DateTimeFormat('en-PH', {dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Manila'}).format(new Date(value));
}
export default function PaymentHistory({ details }) {
  const payments = details.paymentReferences || [], refunds = details.refunds || [];
  return <section aria-label="Payment and refund history" className="space-y-3 border-t border-slate-100 pt-4 dark:border-slate-700">
    <h3 className="flex items-center gap-2 text-xs font-semibold text-slate-600 dark:text-slate-300"><ReceiptText size={15} className="text-slate-400" aria-hidden="true"/>Payment & refund history</h3>
    {payments.length ? <ul className="space-y-2">{payments.map(row => <li key={row.reference} className="rounded-xl border border-slate-200 p-3 text-sm dark:border-slate-700"><div className="flex flex-wrap items-center justify-between gap-2"><span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-700 dark:text-emerald-300"><CheckCircle2 size={14} aria-hidden="true"/>Verified payment</span><strong className="tabular-nums">{consultationMoney(row.amountMinor)}</strong></div>{verifiedDate(row.verifiedAt) && <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">Verified {verifiedDate(row.verifiedAt)} &middot; Asia/Manila</p>}<details className="mt-2 text-xs text-slate-500 dark:text-slate-400"><summary className="cursor-pointer">Payment reference</summary><code className="mt-2 block break-all rounded-lg bg-slate-50 p-2 text-[11px] dark:bg-slate-900">{row.reference}</code></details></li>)}</ul> : <p className="rounded-xl bg-slate-50 px-3 py-2.5 text-xs text-slate-500 dark:bg-slate-900/40 dark:text-slate-400">No verified payment has been recorded.</p>}
    {refunds.length > 0 && <><ul className="space-y-2">{refunds.map(row => <li key={row.id} className="rounded-xl bg-slate-50 p-3 text-sm dark:bg-slate-900"><div className="flex flex-wrap justify-between gap-2"><span className={row.state === 'failed' || row.state === 'unconfirmed' ? 'font-medium text-amber-700 dark:text-amber-300' : 'font-medium'}>{refundLabels[row.state] || 'Refund under review'}</span><strong>{consultationMoney(row.amountMinor)}</strong></div><code className="mt-1 block break-all text-xs text-slate-500 dark:text-slate-400">{row.providerReference || 'Provider reference pending'}</code>{row.state === 'queued' && verifiedDate(row.availableAt) && <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Scheduled: {verifiedDate(row.availableAt)} &middot; Asia/Manila</p>}</li>)}</ul><p className="text-xs leading-relaxed text-slate-500 dark:text-slate-400">&quot;Refund sent&quot; means the provider has processed the request. Wallet or bank posting times may vary.</p></>}
  </section>;
}
