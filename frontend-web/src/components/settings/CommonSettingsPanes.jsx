import LoadingRows from '../ui/LoadingRows';
import { useEffect, useState } from 'react';
import { Camera, Check, HelpCircle, Mail, Phone, Save, UserRound, KeyRound, Laptop, LoaderCircle, LogOut, Monitor, Moon, RefreshCw, Sun } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { changePassword, recoverPassword } from '../../services/sessionAuth';
import { useAuth } from '../../context/AuthContext';
import packageInfo from '../../../package.json';
import PasswordRules from '../ui/PasswordRules';
import { passwordProblem } from '../../utils/passwordRules';

export const settingInput = 'mt-2 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm dark:border-slate-600 dark:bg-slate-900';
export const settingButton = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50';
export const quietButton = 'inline-flex min-h-10 items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-50 disabled:opacity-50 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-700';
const box = 'rounded-2xl border border-slate-200 p-4 sm:p-5 dark:border-slate-700';
const sectionHeading = 'text-base font-semibold text-slate-900 dark:text-slate-100';
const description = 'mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400';
function Notice({ message, error }) { return message ? <p role={error ? 'alert' : 'status'} className={`rounded-xl p-3 text-sm ${error ? 'bg-red-50 text-red-700 dark:bg-red-900/20 dark:text-red-300' : 'bg-blue-50 text-blue-700 dark:bg-blue-900/20 dark:text-blue-300'}`}>{message}</p> : null; }

export function AppearancePane({ preferences, onChange, busy }) {
  return <fieldset disabled={busy} className="space-y-5"><div><h3 className={sectionHeading}>Appearance</h3><p className={description}>Preview changes here, then save them to your account.</p></div>
    <div className="grid grid-cols-3 gap-2">{[['light', 'Light', Sun], ['dark', 'Dark', Moon], ['system', 'Follow device', Monitor]].map(([value, label, Icon]) => <button type="button" key={value} aria-label={`${label} theme`} aria-pressed={preferences.theme === value} onClick={() => onChange({ theme: value })} className={`flex min-h-24 flex-col items-center justify-center gap-2 rounded-xl border-2 p-2 text-xs font-semibold ${preferences.theme === value ? 'border-blue-500 bg-blue-50 text-blue-700 dark:bg-blue-900/20 dark:text-blue-200' : 'border-slate-200 text-slate-500 hover:border-slate-300 dark:border-slate-700 dark:text-slate-300'}`}><Icon size={22} aria-hidden="true" />{label}{preferences.theme === value && <Check size={13} aria-hidden="true" />}</button>)}</div>
    <div className="grid gap-4 sm:grid-cols-2"><label className="text-sm font-medium">Text size<select aria-label="Text size" className={settingInput} value={preferences.textSize} onChange={event => onChange({ textSize: event.target.value })}><option value="normal">Standard</option><option value="large">Large</option><option value="larger">Extra large</option></select></label><label className="text-sm font-medium">Layout density<select aria-label="Layout density" className={settingInput} value={preferences.density} onChange={event => onChange({ density: event.target.value })}><option value="comfortable">Comfortable</option><option value="compact">Compact tables and navigation</option></select></label></div>
    <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-900/30"><p className="font-semibold">Preview text</p><p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Patient and document information should feel comfortable to read.</p></div>
  </fieldset>;
}

export function NotificationPreferencesPane({ preferences, onChange, busy }) {
  return <fieldset disabled={busy} className="space-y-5"><div><h3 className={sectionHeading}>Notification preferences</h3><p className={description}>Choose the updates shown in your notification bell. Your document and appointment records remain available in their pages.</p></div><div className="divide-y divide-slate-100 rounded-xl border border-slate-200 px-4 dark:divide-slate-700 dark:border-slate-700">{[['documents', 'Document updates', 'Requests, review progress, and released documents.'], ['appointments', 'Appointment updates', 'Booking and schedule changes.'], ['system', 'General system updates', 'Routine account and workspace notices.'], ['reminders', 'Reminder notifications', 'Show reminder updates when the service sends them.']].map(([key, title, note]) => <label key={key} className="flex cursor-pointer items-start justify-between gap-4 py-4"><span><span className="block text-sm font-semibold">{title}</span><span className={description}>{note}</span></span><input type="checkbox" aria-label={title} checked={preferences[key]} onChange={event => onChange({ [key]: event.target.checked })} className="mt-1 h-4 w-4 shrink-0" /></label>)}</div><p className="text-xs text-slate-500 dark:text-slate-400">Critical notices and notices requiring action are always shown.</p></fieldset>;
}

export function ProfilePane({ account, draft, onChangeDraft, onSave, onPhoto, onRemovePhoto, busy }) {
  const { currentUser, userRole } = useAuth();
  const { name, phone } = draft;
  const roles = { Secretary: 'Secretary / Front Desk', Doctor: 'Doctor', Patient: 'Patient', Administrator: 'Administrator' };
  const photo = typeof account.photoDataUrl === 'string' && /^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(account.photoDataUrl) ? account.photoDataUrl : '';
  const displayName = name.trim() || account.name || 'Your profile';
  const initials = displayName.split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase();
  const dirty = name !== (account.name || '') || phone !== (account.phone || '');
  return <div className="space-y-5">
    <div><h3 className={sectionHeading}>Your profile</h3><p className={description}>One profile for your account menu and Settings. Keep your photo and contact details up to date.</p></div>
    <div className="overflow-hidden rounded-2xl border border-teal-100 bg-teal-50/50 dark:border-teal-800 dark:bg-teal-900/10">
      <div className="flex flex-wrap items-center gap-4 p-4 sm:p-5"><span className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-2xl border-4 border-white bg-teal-100 text-2xl font-semibold text-teal-700 shadow-xs dark:border-slate-700 dark:bg-teal-900/30 dark:text-teal-200">{photo ? <img alt="Your profile photo" src={photo} className="h-full w-full object-cover" /> : initials}</span><div className="min-w-0 flex-1"><p className="break-words text-lg font-semibold tracking-tight text-slate-900 dark:text-slate-100">{displayName}</p><span className="mt-1.5 inline-flex items-center gap-1.5 rounded-full bg-white px-2.5 py-1 text-[10px] font-semibold text-teal-700 dark:bg-slate-800 dark:text-teal-300"><UserRound size={12} aria-hidden="true" />{roles[userRole] || 'Care workspace'}</span></div></div>
      <div className="flex flex-wrap items-center gap-3 border-t border-teal-100 px-4 py-3 sm:px-5 dark:border-teal-800"><label className={`${quietButton} cursor-pointer bg-white dark:bg-slate-800`}><Camera size={15} aria-hidden="true" />{photo ? 'Replace photo' : 'Add profile photo'}<input type="file" aria-label="Profile photo" accept="image/png,image/jpeg,image/webp" disabled={busy} className="sr-only" onChange={event => { const file = event.target.files?.[0]; if (file) onPhoto(file); event.target.value = ''; }} /></label>{photo && <button type="button" disabled={busy} onClick={onRemovePhoto} className={`${quietButton} bg-white text-red-600 dark:bg-slate-800 dark:text-red-300`}>Remove photo</button>}<p className="text-[11px] leading-relaxed text-slate-500 dark:text-slate-400">PNG, JPEG or WebP, up to 2 MB.<br />Photo changes save immediately.</p></div>
    </div>
    <form onSubmit={event => { event.preventDefault(); onSave({ name: name.trim(), phone: phone.trim() }); }} className="space-y-4">
      <fieldset disabled={busy} className="space-y-4"><legend className="mb-3 text-sm font-semibold text-slate-800 dark:text-slate-100">{userRole === 'Patient' ? 'Account details' : 'Personal details'}</legend>
        <label className="block text-xs font-semibold text-slate-700 dark:text-slate-200">Display name<input aria-label="Display name" className={settingInput} value={name} onChange={event => onChangeDraft({ ...draft, name: event.target.value })} required maxLength={150} autoComplete="name" /><span className="mt-1.5 block text-[11px] font-normal text-slate-500 dark:text-slate-400">{userRole === 'Patient' ? 'Shown in your portal header. Your registered name and patient details are shown below.' : 'Shown in your portal header and profile.'}</span></label>
        <label className="block text-xs font-semibold text-slate-700 dark:text-slate-200">Contact number<div className="relative"><Phone size={15} className="absolute left-3 top-1/2 mt-1 -translate-y-1/2 text-slate-400" aria-hidden="true" /><input aria-label="Contact number" className={`${settingInput} pl-9`} type="tel" placeholder={userRole === 'Secretary' ? 'Phone number or clinic extension' : 'Your contact number'} value={phone} onChange={event => onChangeDraft({ ...draft, phone: event.target.value })} maxLength={40} autoComplete="tel" /></div>{userRole === 'Secretary' && <span className="mt-1.5 block text-[11px] font-normal text-slate-500 dark:text-slate-400">Use your phone number or clinic extension.</span>}</label>
        <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3 dark:border-slate-700 dark:bg-slate-900/30"><p className="flex items-center gap-1.5 text-[11px] font-medium text-slate-500 dark:text-slate-400"><Mail size={13} aria-hidden="true" />Sign-in email<span className="ml-auto rounded-sm bg-slate-100 px-1.5 py-0.5 text-[9px] dark:bg-slate-700">Read only</span></p><p className="mt-2 break-words text-sm font-medium text-slate-700 dark:text-slate-200">{currentUser?.email || 'Not recorded'}</p></div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4 dark:border-slate-700"><p className="text-[11px] text-slate-500 dark:text-slate-400">{dirty ? 'You have unsaved profile changes.' : 'Your saved account details.'}</p><button className={settingButton} type="submit" disabled={!dirty || !name.trim()}>{busy ? <LoaderCircle size={15} className="motion-safe:animate-spin" aria-hidden="true" /> : <Save size={15} aria-hidden="true" />}{busy ? 'Saving...' : 'Save profile'}</button></div>
      </fieldset>
    </form>

  </div>;
}

export function SecurityPane() {
  const { currentUser, logout } = useAuth();
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState(false);
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmation, setConfirmation] = useState('');
  useEffect(() => {
    let live = true;
    FrontendAPI.getBrowserSessions().then(result => { if (!Array.isArray(result.sessions)) throw new Error('Browser sessions could not be read.'); if (live) setSessions(result.sessions); }).catch(cause => { if (live) { setMessage(cause.message); setError(true); } }).finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, []);
  const run = async operation => {
    if (busy) return; setBusy(true); setMessage(''); setError(false);
    try { await operation(); } catch (cause) { setMessage(cause.message || 'The change could not be confirmed. Reload before retrying.'); setError(true); } finally { setBusy(false); }
  };
  const reload = async () => { const result = await FrontendAPI.getBrowserSessions(); if (!Array.isArray(result.sessions)) throw new Error('Browser sessions could not be read.'); setSessions(result.sessions); };
  return <div className="space-y-5"><div><h3 className={sectionHeading}>Account security</h3><p className={description}>Passwords are verified through your sign-in service. Sessions expire locally after 15 minutes of inactivity.</p></div><Notice message={message} error={error} />
    <section className={box}><h4 className="flex items-center gap-2 text-sm font-semibold"><KeyRound size={17} aria-hidden="true" />Change password</h4><form className="mt-4 space-y-3" onSubmit={event => { event.preventDefault(); run(async () => { const weak = passwordProblem(newPassword, currentUser?.email); if (weak) throw new Error(weak); if (newPassword !== confirmation) throw new Error('The new passwords do not match.'); await changePassword(currentPassword, newPassword); setCurrentPassword(''); setNewPassword(''); setConfirmation(''); await logout(); }); }}><fieldset disabled={busy} className="space-y-3"><label className="block text-xs font-medium">Current password<input aria-label="Current password" type="password" autoComplete="current-password" required value={currentPassword} onChange={event => setCurrentPassword(event.target.value)} className={settingInput} /></label><label className="block text-xs font-medium">New password<input aria-label="New password" type="password" autoComplete="new-password" minLength={8} required value={newPassword} onChange={event => setNewPassword(event.target.value)} aria-describedby="settings-password-rules" className={settingInput} /><PasswordRules id="settings-password-rules" password={newPassword} email={currentUser?.email} /></label><label className="block text-xs font-medium">Confirm new password<input aria-label="Confirm new password" type="password" autoComplete="new-password" minLength={8} required value={confirmation} onChange={event => setConfirmation(event.target.value)} className={settingInput} /></label><p className="text-xs text-slate-500 dark:text-slate-400">After updating your password, sign in again with the new password.</p><button type="submit" className={settingButton}>Update password</button></fieldset></form><button type="button" disabled={busy || !currentUser?.email} className="mt-3 text-xs font-semibold text-blue-600 disabled:opacity-50 dark:text-blue-300" onClick={() => run(async () => setMessage(await recoverPassword(currentUser.email)))}>Send a password-reset link instead</button></section>
    <section className={box}><div className="flex items-center justify-between gap-3"><h4 className="flex items-center gap-2 text-sm font-semibold"><Laptop size={17} aria-hidden="true" />Signed-in browser sessions</h4><button type="button" disabled={busy || loading} aria-label="Refresh browser sessions" onClick={() => run(reload)} className={quietButton}><RefreshCw size={14} aria-hidden="true" /></button></div><p className={description}>Last confirmed activity from web sessions registered by this app.</p>{loading ? <><p role="status" className="mt-4 text-sm">Loading sessions…</p><LoadingRows /></> : !sessions.length ? <p className="mt-4 text-sm text-slate-500">No confirmed browser sessions. Try refreshing.</p> : <ul className="mt-3 divide-y divide-slate-100 dark:divide-slate-700">{sessions.map(session => <li key={session.id} className="flex flex-wrap items-center justify-between gap-3 py-3"><div><p className="text-sm font-medium">{session.label}{session.current && <span className="ml-2 rounded-full bg-blue-50 px-2 py-1 text-[10px] text-blue-700 dark:bg-blue-900/20 dark:text-blue-200">This session</span>}</p><p className={description}>{new Date(session.lastSeenAt).toLocaleString('en-PH', { timeZone: 'Asia/Manila' })}</p></div><button type="button" disabled={busy} className={quietButton} aria-label={session.current ? 'Sign out this session' : `Sign out ${session.label}`} onClick={() => run(async () => { await FrontendAPI.endBrowserSession(session.id); if (session.current) await logout({ sessionRevoked: true }); else await reload(); })}><LogOut size={14} aria-hidden="true" />Sign out</button></li>)}</ul>}</section>
  </div>;
}

const guides = {
  Doctor: ['Use Patients to open a patient workspace.', 'Record findings, review diagnostic support, then finalize Assessment & Plan.', 'Find AI Feedback Review in Workspace tools.'],
  Secretary: ['Use Appointments to manage bookings and Patients to find registered patients.', 'Use Record Requests to prepare documents and obtain doctor review when required.', 'Release ready documents so patients can download them.'],
  Patient: ['Use Appointments to request a visit.', 'Use Records & Certificates to request documents and track their progress.', 'Open released documents from your records page.'],
  Administrator: ['Use User Management to manage portal access.', 'Review Audit Logs for recorded account and clinical changes.', 'Review submitted problems in this Help section.'],
};

export function HelpPane() {
  const { userRole } = useAuth();
  const [category, setCategory] = useState('Interface');
  const [details, setDetails] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState(false);
  const [reports, setReports] = useState([]);
  useEffect(() => {
    if (userRole !== 'Administrator') return;
    let live = true;
    FrontendAPI.getProblemReports().then(result => { if (!Array.isArray(result.issues)) throw new Error('Problem reports could not be read.'); if (live) setReports(result.issues); }).catch(cause => { if (live) { setMessage(cause.message); setError(true); } });
    return () => { live = false; };
  }, [userRole]);
  return <div className="space-y-5"><div><h3 className={sectionHeading}>Help & about</h3><p className={description}>EHR Nexus web app · Version {packageInfo.version}</p></div><Notice message={message} error={error} /><section className={box}><h4 className="flex items-center gap-2 text-sm font-semibold"><HelpCircle size={17} aria-hidden="true" />Quick guide</h4><ol className="mt-3 list-decimal space-y-2 pl-5 text-sm leading-relaxed text-slate-600 dark:text-slate-300">{(guides[userRole] || []).map(line => <li key={line}>{line}</li>)}</ol></section>
    <section className={box}><h4 className="text-sm font-semibold">Report a problem</h4><p className={description}>Describe the steps and what you expected. Leave patient names and clinical details out of the report.</p><form className="mt-4 space-y-3" onSubmit={async event => { event.preventDefault(); if (busy) return; setBusy(true); setMessage(''); setError(false); try { const result = await FrontendAPI.reportProblem({ category, description: details, version: packageInfo.version }); setMessage(result.message || 'Problem report submitted.'); setDetails(''); if (userRole === 'Administrator') { const response = await FrontendAPI.getProblemReports(); setReports(response.issues); } } catch (cause) { setMessage(cause.message || 'Report could not be confirmed.'); setError(true); } finally { setBusy(false); } }}><fieldset disabled={busy} className="space-y-3"><label className="block text-xs font-medium">Category<select aria-label="Problem category" value={category} onChange={event => setCategory(event.target.value)} className={settingInput}>{['Interface', 'Loading', 'Account', 'Other'].map(value => <option key={value}>{value}</option>)}</select></label><label className="block text-xs font-medium">What happened?<textarea aria-label="Problem description" rows={4} required maxLength={2000} value={details} onChange={event => setDetails(event.target.value)} className={settingInput} /></label><button type="submit" className={settingButton}>{busy ? <LoaderCircle size={16} className="motion-safe:animate-spin" aria-hidden="true" /> : null}Submit report</button></fieldset></form></section>
    {userRole === 'Administrator' && <section className={box}><h4 className="text-sm font-semibold">Reported problems</h4><p className={description}>Latest 100 reports submitted through the app.</p>{!reports.length ? <p className="mt-3 text-sm text-slate-500">No reports to review.</p> : <ul className="mt-3 space-y-3">{reports.map(report => <li key={report.id} className="rounded-xl bg-slate-50 p-3 dark:bg-slate-900/30"><div className="flex items-center justify-between gap-3"><span className="text-xs font-semibold">{report.category} · {report.status}</span><button type="button" disabled={busy} className={quietButton} onClick={async () => { setBusy(true); try { await FrontendAPI.resolveProblemReport(report.id, report.status === 'Resolved' ? 'Open' : 'Resolved'); const response = await FrontendAPI.getProblemReports(); setReports(response.issues); } catch (cause) { setMessage(cause.message); setError(true); } finally { setBusy(false); } }}>{report.status === 'Resolved' ? 'Reopen' : 'Resolve'}</button></div><p className="mt-2 whitespace-pre-wrap break-words text-sm">{report.description}</p></li>)}</ul>}</section>}
  </div>;
}
