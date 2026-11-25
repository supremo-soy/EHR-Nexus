export const adminRoles = {Patient:'Patient', Doctor:'Doctor', Secretary:'Medical Secretary', ClinicAdmin:'Clinic Administrator', Administrator:'Administrator'};
export const adminPanel = 'rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800';
export const adminInput = 'min-h-11 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500/30 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-100';
export const adminButton = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:hover:bg-slate-700';
export function adminDate(value) {
  if (value === null || value === undefined || value === '') return 'Not recorded';
  const date = new Date(value);
  return Number.isFinite(date.getTime()) ? new Intl.DateTimeFormat('en-PH',{dateStyle:'medium',timeStyle:'short',timeZone:'Asia/Manila'}).format(date) : 'Not recorded';
}
export function auditAction(value) {
  if (typeof value !== 'string' || !value.trim()) return 'Action not recorded';
  return value.replace(/^(GET|POST|PUT|PATCH|DELETE):/, '$1 / ').replaceAll('_',' ');
}
export function auditCsv(rows) {
  return rows.map(row=>row.map(value=>'"'+String(value ?? '').replace(/^([\s]*[=+\-@])/, "'$1").replaceAll('"','""')+'"').join(',')).join('\r\n');
}
