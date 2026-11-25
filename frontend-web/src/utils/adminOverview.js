import { subscriptionStates } from './subscriptions';
import { daysLeft } from './clinicOverview';

const things = (count, one, many) => `${count} ${count === 1 ? one : many}`;
const isActive = row => row.isActive !== false;

/** Active, setup-pending and deactivated accounts of one role. */
export function accountCounts(users, role) {
  const rows = users.filter(row => row.role === role);
  return { active: rows.filter(row => isActive(row) && !row.invitationPending).length, pending: rows.filter(row => row.invitationPending).length,
    inactive: rows.filter(row => !isActive(row) && !row.invitationPending).length };
}

export function accountNote({ pending, inactive }) {
  return [pending && `${pending} in setup`, inactive && `${inactive} inactive`].filter(Boolean).join(' · ') || 'All accounts active';
}

/** What the EHR Nexus administrator should act on. Lists that did not load are skipped, never counted as clear. */
export function adminAttention({ registrations, clinics, subscriptions, problems }, now = Date.now()) {
  const items = [], add = (key, count, one, many, path) => { if (count) items.push({ key, text: things(count, one, many), path }); };
  const plans = subscriptions?.clinics || [];
  add('registrations', (registrations || []).filter(row => row.state === 'pending-review').length, 'clinic registration is waiting to be verified', 'clinic registrations are waiting to be verified', '/admin/clinics');
  add('services', problems, 'service check needs attention', 'service checks need attention', '#service-readiness');
  add('readonly', plans.filter(row => row.status === 'read-only').length, 'clinic is read-only because its subscription ended', 'clinics are read-only because their subscriptions ended', '/admin/subscriptions');
  add('grace', plans.filter(row => row.status === 'grace').length, 'clinic has a payment due', 'clinics have a payment due', '/admin/subscriptions');
  add('ending', plans.filter(row => { const left = daysLeft(row, now); return left !== null && left <= 7; }).length, 'clinic plan ends within 7 days', 'clinic plans end within 7 days', '/admin/subscriptions');
  add('inactive', (clinics || []).filter(row => row.clinicAdmin?.state === 'inactive').length, 'clinic has a deactivated administrator', 'clinics have a deactivated administrator', '/admin/clinics');
  return items;
}

/** [status, label, tone, count] of every subscription status, in a fixed order. */
export function planBreakdown(subscriptions) {
  return Object.entries(subscriptionStates).map(([status, [label]]) => [status, label, subscriptions.clinics.filter(row => row.status === status).length]);
}
