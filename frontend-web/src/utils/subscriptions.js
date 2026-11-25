export const subscriptionStates = {
  'not-started': ['No subscription', 'neutral'], trial: ['Free trial', 'review'], active: ['Active', 'done'], grace: ['Payment due', 'waiting'], 'read-only': ['Read-only', 'problem'],
};
export const peso = minor => Number.isSafeInteger(minor) ? new Intl.NumberFormat('en-PH', { style: 'currency', currency: 'PHP', maximumFractionDigits: minor % 100 ? 2 : 0 }).format(minor / 100) : 'Price unavailable';
export function dayText(value) {
  const date = new Date(value);
  return value && Number.isFinite(date.getTime()) ? new Intl.DateTimeFormat('en-PH', { dateStyle: 'long', timeZone: 'Asia/Manila' }).format(date) : 'Not recorded';
}
export const intervalText = value => value === 'yearly' ? 'Yearly' : value === 'monthly' ? 'Monthly' : '';
/** Plain sentence for the clinic administrator about where the subscription stands. */
export function subscriptionSentence(row) {
  if (row.status === 'trial') return `Your free trial ends on ${dayText(row.periodEnd)}.`;
  if (row.status === 'active') return `Your ${row.planLabel} plan is paid until ${dayText(row.periodEnd)}.`;
  if (row.status === 'grace') return `Your ${row.planLabel} subscription ended on ${dayText(row.periodEnd)}. Everything works until ${dayText(row.readOnlyOn)}, then the clinic becomes read-only.`;
  if (row.status === 'read-only') return `Your subscription ended, so the clinic is read-only. Records can still be viewed. Choose a plan to continue.`;
  return 'This clinic has no subscription yet, so no limits apply. Choosing a plan starts one.';
}
/** Only PayMongo's own checkout page may be opened. */
export function safeCheckout(value) {
  try { const url = new URL(value); return url.protocol === 'https:' && url.hostname === 'checkout.paymongo.com' && !url.port && !url.username ? url.href : ''; } catch { return ''; }
}
