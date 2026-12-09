import { dayText, subscriptionSentence } from './subscriptions';

const OPEN = ['preparing', 'pending', 'awaiting-approval', 'expired', 'needs-review', 'blocked'];
const DAY = 86400000;
const usageNames = { aiUses: 'AI-assisted analyses', labReads: 'lab reports' };
const whole = value => Number(value).toLocaleString('en-PH');
const things = (count, one, many) => `${count} ${count === 1 ? one : many}`;

/** Days until the plan ends, counted up, or null when there is no running plan. */
export function daysLeft(subscription, now = Date.now()) {
  const end = new Date(subscription?.periodEnd || '').getTime();
  return ['trial', 'active'].includes(subscription?.status) && Number.isFinite(end) ? Math.max(0, Math.ceil((end - now) / DAY)) : null;
}

/** What the clinic administrator should act on, most important first. */
export function attentionItems({ subscription, doctorInvitations = [], secretaryInvitations = [], emailConfigured }, now = Date.now()) {
  const items = [], add = (key, text, path) => items.push({ key, text, path });
  if (['grace', 'read-only'].includes(subscription?.status)) add('plan', subscriptionSentence(subscription), '/clinic/subscription');
  const left = daysLeft(subscription, now);
  if (left !== null && left <= 7) add('plan', `${subscription.status === 'trial' ? 'Your free trial' : `Your ${subscription.planLabel} plan`} ends on ${dayText(subscription.periodEnd)}.`, '/clinic/subscription');
  for (const [field, name] of Object.entries(usageNames)) {
    const used = subscription?.usage?.[field], limit = subscription?.limits?.[field];
    if (limit && used >= limit) add(field, `All ${whole(limit)} ${name} in your plan have been used.`, '/clinic/subscription');
    else if (limit && used >= limit * 0.8) add(field, `${whole(used)} of ${whole(limit)} ${name} have been used.`, '/clinic/subscription');
  }
  const approvals = doctorInvitations.filter(row => row.state === 'awaiting-approval').length;
  if (approvals) add('approvals', `${things(approvals, 'doctor is', 'doctors are')} waiting for your approval`, '/clinic/doctors');
  for (const [rows, one, many, path] of [[doctorInvitations, 'doctor', 'doctors', '/clinic/doctors'], [secretaryInvitations, 'secretary', 'secretaries', '/clinic/secretaries']]) {
    const open = rows.filter(row => OPEN.includes(row.state));
    const expired = open.filter(row => row.state === 'expired').length;
    const blocked = open.filter(row => ['blocked', 'needs-review'].includes(row.state)).length;
    const unsent = open.filter(row => ['preparing', 'pending'].includes(row.state) && ['not-sent', 'unconfirmed'].includes(row.deliveryState)).length;
    if (expired) add(one + 'expired', `${things(expired, `${one} invitation`, `${one} invitations`)} expired`, path);
    if (unsent) add(one + 'unsent', `The invitation email to ${things(unsent, one, many)} is not confirmed as sent`, path);
    if (blocked) add(one + 'blocked', `${things(blocked, `${one} invitation needs`, `${one} invitations need`)} your review`, path);
  }
  if (emailConfigured === false) add('email', 'Invitation email is not set up on the server. Ask the EHR Nexus administrator.', null);
  return items;
}

/** First steps of a new clinic. A step that cannot be confirmed is left out, never shown as unfinished. */
export function setupSteps({ clinic, doctors, secretaries, patients }) {
  return [
    { key: 'details', label: 'Complete the clinic details', path: '/clinic/details', done: Boolean(clinic?.address && (clinic.phone || clinic.email)) },
    { key: 'doctor', label: 'Invite and approve your first doctor', path: '/clinic/doctors', done: doctors > 0 },
    { key: 'secretary', label: 'Invite a secretary, who registers the patients', path: '/clinic/secretaries', done: secretaries > 0 },
    ...(patients ? [{ key: 'patient', label: 'Your secretary registers the first patient', path: null, done: patients.total > 0 }] : []),
  ];
}

export function dayLabel(date, today) {
  if (date === today) return 'Today';
  return new Intl.DateTimeFormat('en-PH', { weekday: 'short', timeZone: 'UTC' }).format(new Date(`${date}T12:00:00Z`));
}
