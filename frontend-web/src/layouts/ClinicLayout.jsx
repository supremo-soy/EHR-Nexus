import { useState } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { Building2, ClipboardList, CreditCard, LayoutDashboard, LogOut, Settings, ShieldCheck, Stethoscope } from 'lucide-react';
import { reportClientFailure } from '../services/clientDiagnostics';
import AccountAvatar from '../components/ui/AccountAvatar';
import BrandLogo from '../components/ui/BrandLogo';
import MobileNavigation from '../components/ui/MobileNavigation';
import NotificationCenter from '../components/notifications/NotificationCenter';
import PortalSettingsModal from '../components/settings/PortalSettingsModal';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import { inAndroidApp } from '../utils/appShell';

const navItems = [
  { path: '/clinic', label: 'Overview', icon: LayoutDashboard },
  { path: '/clinic/doctors', label: 'Doctors', icon: Stethoscope },
  { path: '/clinic/secretaries', label: 'Secretaries', icon: ClipboardList },
  { path: '/clinic/subscription', label: 'Subscription', icon: CreditCard },
  { path: '/clinic/details', label: 'Clinic details', icon: Building2 },
];

/** The phone app is for doctors and patients; clinic administration and its checkout need a browser. */
export default function ClinicLayout() {
  return inAndroidApp() ? <BrowserOnly /> : <ClinicPortal />;
}

function BrowserOnly() {
  const { logout } = useAuth();
  return <main id="main-content" tabIndex={-1} className="flex min-h-dvh flex-col items-center justify-center bg-[#F8FAFC] p-8 text-center text-slate-800 dark:bg-slate-900 dark:text-slate-100">
    <BrandLogo className="w-40" />
    <h1 className="mt-6 text-xl font-bold">Use a browser for clinic administration</h1>
    <p className="mt-2 max-w-sm text-sm text-slate-600 dark:text-slate-300">This app is for doctors and patients. Open {window.location.host} on a computer or in your phone’s browser and sign in there.</p>
    <button type="button" onClick={() => logout()} className="mt-6 min-h-12 rounded-xl bg-blue-600 px-6 text-sm font-semibold text-white hover:bg-blue-700">Sign out</button>
  </main>;
}

function ClinicPortal() {
  const navigate = useNavigate();
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const { addToast } = useToast();
  const { currentUser, userProfile, logout } = useAuth();
  const handleLogout = () => logout().then(() => { navigate('/'); addToast('Successfully logged out.', 'success'); })
    .catch(error => { reportClientFailure('ClinicLayout', error); navigate('/'); });

  return <div className="portal-frame flex h-screen bg-[#F8FAFC] text-slate-800 dark:bg-slate-900 dark:text-slate-100">
    <aside className="portal-sidebar z-10 hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white text-slate-700 lg:flex dark:border-slate-600 dark:bg-slate-700 dark:text-slate-100">
      <div className="border-b border-slate-100 p-5 dark:border-slate-600"><BrandLogo className="w-full" /><p className="mt-3 break-words text-xs font-semibold text-slate-500 dark:text-slate-200">{userProfile?.clinic || 'Clinic administration'}</p></div>
      <nav className="flex-1 space-y-1 overflow-y-auto px-4 py-6" aria-label="Clinic administration">
        {navItems.map(item => <NavLink key={item.path} to={item.path} end={item.path === '/clinic'} className={({ isActive }) => 'flex items-center gap-3 rounded-lg px-4 py-2.5 font-medium transition-all duration-200 ' + (isActive
          ? 'bg-blue-50 text-blue-700 dark:bg-blue-500/20 dark:text-blue-100' : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-100 dark:hover:bg-slate-600')}><item.icon size={20} aria-hidden="true" />{item.label}</NavLink>)}
      </nav>
      <div className="border-t border-slate-100 p-4 dark:border-slate-600">
        <div className="mb-3 flex items-center gap-2 px-4 py-2 text-xs text-slate-500 dark:text-slate-200"><ShieldCheck size={15} aria-hidden="true" />No access to patient records</div>
        <button type="button" onClick={() => setIsSettingsOpen(true)} className="mb-1 flex w-full items-center gap-3 rounded-xl px-4 py-3 font-medium text-slate-600 transition hover:bg-slate-100 dark:text-slate-100 dark:hover:bg-slate-600"><Settings size={20} aria-hidden="true" />Settings</button>
        <button type="button" onClick={handleLogout} className="mt-1 flex w-full items-center gap-3 rounded-xl px-4 py-3 font-medium text-red-600 transition-colors hover:bg-red-50 dark:text-red-200 dark:hover:bg-red-400/10"><LogOut size={20} aria-hidden="true" />Logout</button>
      </div>
    </aside>
    <div className="flex h-dvh min-w-0 flex-1 flex-col overflow-hidden">
      <MobileNavigation items={navItems} onLogout={handleLogout} onSettings={() => setIsSettingsOpen(true)} />
      <header className="portal-header z-10 flex h-20 items-center justify-between border-b border-slate-100 bg-white px-3 shadow-xs sm:px-6 dark:border-slate-700/60 dark:bg-slate-800/80">
        <div className="min-w-0 truncate text-lg font-bold">Clinic administration</div>
        <div className="flex items-center gap-2 sm:gap-4"><NotificationCenter />
          <div className="flex items-center gap-3 border-l pl-3 dark:border-slate-700"><div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-100 font-bold text-blue-600 dark:bg-slate-700 dark:text-blue-400"><AccountAvatar>CA</AccountAvatar></div>
            <div className="hidden text-left md:block"><p className="text-sm font-bold">{userProfile?.name || currentUser?.email || 'Clinic administrator'}</p><p className="text-xs font-medium text-slate-500 dark:text-slate-400">Clinic Administrator</p></div></div>
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="relative flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8"><Outlet /></main>
    </div>
    <PortalSettingsModal isOpen={isSettingsOpen} onClose={() => setIsSettingsOpen(false)} />
  </div>;
}
