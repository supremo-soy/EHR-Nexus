import FirebaseManagement from './FirebaseManagement';
import LoadingRows from '../ui/LoadingRows';
import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { ArrowUpRight, Bell, Building2, Clock3, LoaderCircle, MessageSquare, Palette, ShieldCheck, UserCircle, Users } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { getThemeMode, useTheme } from '../../hooks/useTheme';
import { FrontendAPI } from '../../services/api';
import { applyReadingPreferences, normalizePreferences } from '../../utils/accountPreferences';
import { publishScreenPreference } from '../../services/screenTimeout';
import ScreenTimeoutSetting from './ScreenTimeoutSetting';
import Modal from '../ui/Modal';
import PatientDetailsPane from './PatientDetailsPane';
import DoctorDetailsPane from './DoctorDetailsPane';
import ClinicDetailsPane from './ClinicDetailsPane';
import { AppearancePane, NotificationPreferencesPane, ProfilePane, SecurityPane, settingButton, quietButton } from './CommonSettingsPanes';

function SettingsContent({ onClose, initialTab = 'appearance' }) {
  const { currentUser, userRole, userProfile, setUserProfile, applySessionPolicy } = useAuth();
  const { setTheme } = useTheme();
  const navigate = useNavigate(); const location = useLocation();
  const [tab, setTab] = useState(() => ['appearance','profile','clinic','notifications','security'].includes(initialTab) ? initialTab : 'appearance');
  const [clinicSaves, setClinicSaves] = useState(0);
  // A doctor whose only clinic has its own administrator has no clinic settings or staff tools.
  const [ownClinic, setOwnClinic] = useState(false);
  const [profileVisited, setProfileVisited] = useState(initialTab === 'profile');
  const selectTab = value => { if (value === 'profile') setProfileVisited(true); setTab(value); };
  const [account, setAccount] = useState(null);
  const [draft, setDraft] = useState({ name: '', phone: '' });
  const [preferences, setPreferences] = useState(() => normalizePreferences({ ...userProfile?.preferences, theme: getThemeMode() }));
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState(false);
  const lock = useRef(false); const owner = useRef(currentUser?.uid); const generation = useRef(0);
  const saved = useRef(preferences);
  const timeoutRevision = useRef(-1);
  const prefix = useId(); const tabButtons = useRef(null);
  const uid = currentUser?.uid;
  const apply = useCallback(value => { const normalized = normalizePreferences(value); setTheme(normalized.theme); applyReadingPreferences(normalized); }, [setTheme]);
  useEffect(() => {
    const sync = () => setPreferences(previous => ({ ...previous, theme: getThemeMode() }));
    const storage = event => {
      if (event.key === 'theme' || event.key === null) sync();
      if (event.key !== `ehr-screen-preference:${uid}`) return;
      try {
        const row = JSON.parse(event.newValue);
        if (row?.type !== 'preference' || !Number.isInteger(row.revision) || row.revision <= timeoutRevision.current) return;
        timeoutRevision.current = row.revision;
        const minutes = normalizePreferences({ screenTimeoutMinutes: row.minutes }).screenTimeoutMinutes;
        saved.current = { ...saved.current, screenTimeoutMinutes: minutes };
        setPreferences(previous => ({ ...previous, screenTimeoutMinutes: minutes }));
      } catch { /* Ignore malformed cross-tab notifications. */ }
    };
    window.addEventListener('ehr-theme-change', sync);
    window.addEventListener('storage', storage);
    return () => { window.removeEventListener('ehr-theme-change', sync); window.removeEventListener('storage', storage); };
  }, [uid]);
  const load = useCallback(async () => {
    const run = ++generation.current; setLoading(true); setMessage(''); setError(false);
    try {
      const [value, clinics] = await Promise.all([FrontendAPI.getAccount(), userRole === 'Doctor' ? Promise.resolve(FrontendAPI.getClinicDetails?.()).catch(() => []) : []]);
      if (!Number.isInteger(value?.revision) || !value.preferences) throw new Error('Account settings could not be read.');
      if (owner.current !== uid || run !== generation.current) return;
      setOwnClinic(!(Array.isArray(clinics) && clinics.length === 1 && clinics[0].managedByClinic === true));
      timeoutRevision.current = value.revision;
      setAccount(value); setDraft({ name: value.name || '', phone: value.phone || '' });
      saved.current = normalizePreferences({ ...value.preferences, theme: getThemeMode() }); setPreferences(saved.current); apply(saved.current);
    } catch (cause) { if (owner.current === uid && run === generation.current) { setMessage(cause.message || 'Settings unavailable.'); setError(true); } }
    finally { if (owner.current === uid && run === generation.current) setLoading(false); }
  }, [uid, apply, userRole]);
  useEffect(() => {
    const actor = owner, requests = generation, savedValue = saved;
    actor.current = uid;
    load();
    return () => { actor.current = undefined; requests.current++; apply(savedValue.current); };
  }, [load, apply, uid]);
  const update = value => {
    if (owner.current !== uid) return;
    if (!Number.isInteger(value?.revision) || !value.preferences) throw new Error('The account change could not be confirmed. Reload settings.');
    timeoutRevision.current = value.revision;
    setAccount(value); saved.current = normalizePreferences(value.preferences); setPreferences(saved.current); apply(saved.current);
    publishScreenPreference(uid, saved.current.screenTimeoutMinutes, value.revision);
    setUserProfile?.(previous => ({ ...previous, name: value.name, phone: value.phone, photoDataUrl: value.photoDataUrl, preferences: value.preferences, settingsRevision: value.revision }));
  };
  const run = async operation => {
    if (lock.current) return; lock.current = true; setBusy(true); setMessage(''); setError(false);
    try { await operation(); if (owner.current === uid) setMessage('Changes saved.'); }
    catch (cause) { if (owner.current === uid) { setMessage(cause.message || 'Change unconfirmed. Reload settings before retrying.'); setError(true); } }
    finally { lock.current = false; if (owner.current === uid) setBusy(false); }
  };
  const save = changes => run(async () => { const result = await FrontendAPI.saveAccount({ ...changes, expectedRevision: account.revision }); if (owner.current !== uid) return; applySessionPolicy?.(result.sessionPolicy, uid); update(result.account); });
  const photo = file => run(async () => { if (file.size > 2 * 1024 * 1024) throw new Error('Choose a profile image of 2 MB or smaller.'); const result = await FrontendAPI.uploadAccountPhoto(file, account.revision); update(result.account); });
  const preview = changes => { const value = { ...preferences, ...changes }; setPreferences(value); apply(value); setMessage(''); };
  const administrator = userRole === 'Administrator';
  const tools = ['Doctor', 'Administrator'].includes(userRole) ? [
    ...(!administrator ? [{ title: 'AI Feedback Review', description: 'Review AI suggestions and clinician feedback.', path: '/dashboard/feedback', icon: MessageSquare, tone: 'bg-violet-50 text-violet-600 dark:bg-violet-900/30 dark:text-violet-300' }] : []),
    ...(!administrator && !ownClinic ? [] : [{ title: administrator ? 'User Management' : 'Staff Management', description: administrator ? 'Manage portal access.' : 'See your clinic team and clinic requests.', path: administrator ? '/admin/users' : '/dashboard/staff', icon: Users, tone: 'bg-teal-50 text-teal-600 dark:bg-teal-900/30 dark:text-teal-300' }]),
  ] : [];
  const tabs = [['appearance', 'Appearance', Palette], ['profile', 'Profile', UserCircle], ...(userRole === 'Doctor' && ownClinic ? [['clinic', 'Clinic', Building2]] : []), ['notifications', 'Notifications', Bell], ['security', 'Security', ShieldCheck], ...(tools.length ? [['tools', 'Workspace tools', Users]] : [])];
  const dirty = account && JSON.stringify(normalizePreferences(account.preferences)) !== JSON.stringify(preferences);
  const keyboard = event => {
    const buttons = [...tabButtons.current.querySelectorAll('button')]; const index = buttons.indexOf(document.activeElement);
    if (!['ArrowRight', 'ArrowLeft', 'ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault(); const next = event.key === 'Home' ? 0 : event.key === 'End' ? buttons.length - 1 : (index + (['ArrowRight', 'ArrowDown'].includes(event.key) ? 1 : -1) + buttons.length) % buttons.length;
    selectTab(tabs[next][0]); buttons[next].focus();
  };
  return <div>
    <div className="flex flex-col sm:min-h-[480px] sm:flex-row">
      <nav ref={tabButtons} role="tablist" aria-label="Settings sections" onKeyDown={keyboard} className="flex shrink-0 gap-1 overflow-x-auto border-b border-slate-100 bg-slate-50/50 p-3 sm:sticky sm:top-0 sm:w-48 sm:self-start sm:flex-col sm:border-b-0 sm:border-r dark:border-slate-700 dark:bg-slate-900/30">{tabs.map(([value, title, Icon]) => <button type="button" role="tab" key={value} id={`${prefix}-${value}`} aria-selected={tab === value} aria-controls={`${prefix}-panel`} tabIndex={tab === value ? 0 : -1} disabled={busy} onClick={() => selectTab(value)} className={`inline-flex min-h-11 shrink-0 items-center gap-2 whitespace-nowrap rounded-xl px-3 text-left text-xs font-semibold ${tab === value ? 'bg-blue-50 text-blue-700 dark:bg-blue-900/30 dark:text-blue-200' : 'text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-700/40'}`}><Icon size={16} aria-hidden="true" />{title}</button>)}</nav>
      <section role="tabpanel" id={`${prefix}-panel`} aria-labelledby={`${prefix}-${tab}`} className="min-w-0 flex-1 space-y-4 p-4 sm:p-6">
        {message && <div role={error ? 'alert' : 'status'} className={`rounded-xl p-3 text-sm ${error ? 'bg-red-50 text-red-700 dark:bg-red-900/20 dark:text-red-300' : 'bg-blue-50 text-blue-700 dark:bg-blue-900/20 dark:text-blue-300'}`}>{message}{error && <button type="button" disabled={busy} onClick={load} className="ml-2 font-semibold underline">Reload settings</button>}</div>}
        {loading ? <><div role="status" className="flex items-center gap-2 py-8 text-sm text-slate-500"><LoaderCircle size={18} className="motion-safe:animate-spin" aria-hidden="true" />Loading account settings&#8230;</div><LoadingRows /></> : !account ? <p className="text-sm text-slate-500">Reload settings to continue.</p> : <>
          {tab === 'appearance' && <AppearancePane preferences={preferences} onChange={preview} busy={busy} />}
          {tab === 'notifications' && <NotificationPreferencesPane preferences={preferences} onChange={preview} busy={busy} />}
          {(['Patient','Doctor'].includes(userRole) ? profileVisited : tab === 'profile') && <div hidden={tab !== 'profile'} className="space-y-6"><ProfilePane account={account} draft={draft} onChangeDraft={setDraft} onSave={save} onPhoto={photo} onRemovePhoto={() => save({ removePhoto: true })} busy={busy} />
            {userRole === 'Doctor' && <div className="border-t border-slate-100 pt-6 dark:border-slate-700"><DoctorDetailsPane section="profile" busy={busy} run={run} refreshKey={clinicSaves} /></div>}
            {userRole === 'Patient' && <div className="border-t border-slate-100 pt-6 dark:border-slate-700"><PatientDetailsPane busy={busy} run={run} onReload={() => { setMessage(''); setError(false); }} /></div>}
          </div>}
          {tab === 'security' && <><ScreenTimeoutSetting value={preferences.screenTimeoutMinutes} busy={busy} onChange={minutes => save({ preferences: { ...saved.current, screenTimeoutMinutes: minutes } })} /><SecurityPane /></>}
          {tab === 'tools' && <div className="space-y-4"><div><h3 className="text-base font-semibold">Workspace tools</h3><p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Tools available for your account role.</p></div>{administrator && <FirebaseManagement/>}{tools.map(tool => <button type="button" key={tool.path} onClick={() => { onClose(); navigate(tool.path); }} className="group flex min-h-20 w-full items-center gap-3 rounded-xl border border-slate-200 p-4 text-left hover:border-blue-300 hover:bg-blue-50/40 dark:border-slate-700 dark:hover:border-blue-700 dark:hover:bg-blue-900/10"><span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${tool.tone}`}><tool.icon size={19} aria-hidden="true" /></span><span className="min-w-0 flex-1"><span className="block text-sm font-semibold">{tool.title}</span><span className="mt-1 block text-xs text-slate-500 dark:text-slate-400">{tool.description}</span>{location.pathname === tool.path && <span className="mt-1 block text-[10px] text-blue-600 dark:text-blue-300">Current page</span>}</span><ArrowUpRight size={17} className="shrink-0 text-slate-400" aria-hidden="true" /></button>)}</div>}
          {tab === 'clinic' && userRole === 'Doctor' && ownClinic && <div className="space-y-6"><div className="rounded-2xl border border-slate-200 p-4 sm:p-5 dark:border-slate-700"><ClinicDetailsPane /></div><DoctorDetailsPane section="clinic" busy={busy} run={run} onSaved={() => setClinicSaves(count => count + 1)} /></div>}
        </>}
      </section>
    </div>
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 sm:px-6 dark:border-slate-700"><p className="flex items-center gap-1.5 text-[11px] text-slate-500 dark:text-slate-400"><Clock3 size={13} aria-hidden="true" />{preferences.screenTimeoutMinutes === 0 ? 'Asia/Manila · Automatic session timeouts disabled' : 'Asia/Manila · Server session: 15-minute idle limit'}</p><div className="flex gap-2">{['appearance', 'notifications'].includes(tab) && <button type="button" className={settingButton} disabled={loading || busy || !account || !dirty} onClick={() => save({ preferences })}>{busy ? 'Saving...' : 'Save preferences'}</button>}<button type="button" className={quietButton} disabled={busy} onClick={onClose}>Done</button></div></div>
  </div>;
}

export default function PortalSettingsModal({ isOpen, onClose, initialTab = 'appearance' }) {
  const { currentUser } = useAuth();
  return <Modal isOpen={isOpen} onClose={onClose} title="Settings" width="max-w-4xl"><SettingsContent key={currentUser?.uid} onClose={onClose} initialTab={initialTab} /></Modal>;
}
