import {reportClientFailure} from '../services/clientDiagnostics';
import AccountAvatar from '../components/ui/AccountAvatar';
import PortalSettingsModal from '../components/settings/PortalSettingsModal';
import SetupNotice from '../components/ui/SetupNotice';
import SubscriptionNotice from '../components/ui/SubscriptionNotice';
import MobileNavigation from '../components/ui/MobileNavigation';
import BrandLogo from '../components/ui/BrandLogo';
import { useState } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import NotificationCenter from '../components/notifications/NotificationCenter';
import { LayoutDashboard, Users, Calendar, CreditCard, FileCheck, FileText, Settings, LogOut, Search, UserCog, Clock } from 'lucide-react';

const navItems = [
  { path: '/secretary', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/secretary/appointments', label: 'Appointments', icon: Calendar },
  { path: '/secretary/schedules', label: 'Doctor Schedules', icon: Clock },
  { path: '/secretary/payments', label: 'Payments & Refunds', icon: CreditCard },
  { path: '/secretary/patients', label: 'Patients', icon: Users },
  { path: '/secretary/documents', label: 'Uploaded Documents', icon: FileText },
  { path: '/secretary/requests', label: 'Record Requests', icon: FileCheck },
];

export default function SecretaryLayout() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { logout, currentUser, userProfile } = useAuth();

  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [settingsSection, setSettingsSection] = useState('appearance');
  const openSettings = (section = 'appearance') => { setSettingsSection(section); setIsSettingsOpen(true); };


  const handleLogout = () => {
    logout().then(() => {
      navigate('/');
      addToast('Successfully logged out.', 'success');
    }).catch(err => {
      reportClientFailure('SecretaryLayout',err);
      navigate('/');
    });
  };

  return (
    <div className="portal-frame flex h-screen bg-[#F8FAFC] dark:bg-slate-900 text-slate-800 dark:text-slate-100">
      <aside className="portal-sidebar hidden lg:flex shrink-0 w-64 bg-white dark:bg-slate-800 border-r border-slate-100 dark:border-slate-700/60 flex flex-col shadow-xs z-10 text-slate-800 dark:text-slate-200">
        <div className="p-5 border-b border-slate-100 dark:border-slate-700">
          <BrandLogo className="w-full" />
        </div>

        <nav className="flex-1 px-4 py-6 space-y-1 overflow-y-auto">
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/secretary'}
              className={({ isActive }) => `
                flex items-center gap-3 px-4 py-2.5 rounded-lg transition-all duration-200 font-medium
                ${isActive
                  ? 'bg-blue-50 dark:bg-blue-900/20 text-blue-700 dark:text-blue-400'
                  : 'text-slate-500 dark:text-slate-400 hover:bg-slate-50 dark:hover:bg-slate-700/50 dark:hover:bg-slate-700 hover:text-slate-800 dark:text-slate-100 dark:hover:text-slate-100'}
              `}
            >
              <item.icon size={20} />
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-100 dark:border-slate-700">
          <button
            onClick={() => openSettings()}
            className="flex items-center gap-3 px-4 py-3 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-100 hover:bg-slate-50 dark:hover:bg-slate-700/50 dark:hover:bg-slate-700 w-full rounded-xl transition-colors font-medium"
          >
            <Settings size={20} />
            Settings
          </button>
          <button
            onClick={handleLogout}
            className="flex items-center gap-3 px-4 py-3 text-danger hover:bg-danger/10 dark:hover:bg-danger/20 w-full rounded-xl transition-colors font-medium mt-1"
          >
            <LogOut size={20} />
            Logout
          </button>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col h-dvh overflow-hidden">
        <MobileNavigation items={navItems} onLogout={handleLogout} onSettings={() => openSettings()} />
        <header className="portal-header h-20 bg-white dark:bg-slate-800/80 backdrop-blur-md border-b border-slate-100 dark:border-slate-700/60 flex items-center justify-between px-3 sm:px-6 z-10">
          <div className="relative min-w-0 flex-1 max-w-96 group">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 dark:text-slate-500 dark:text-slate-400 group-focus-within:text-blue-600 transition-colors" size={20} />
            <input
              type="text"
              placeholder="Search patients, requests..."
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 dark:bg-slate-900 border border-transparent dark:border-slate-700 rounded-xl focus:bg-white dark:bg-slate-800 dark:focus:bg-slate-800 focus:border-blue-600/30 focus:ring-4 focus:ring-blue-600/10 outline-hidden transition-all placeholder:text-slate-400 dark:placeholder:text-slate-500 dark:text-slate-400 text-slate-800 dark:text-slate-100"
            />
          </div>
          <div className="flex items-center gap-4">
            <NotificationCenter />
            <button type="button" aria-label="Open my profile" title="Profile and account settings"
              className="group flex min-w-0 items-center gap-3 rounded-xl border-l py-1.5 pl-3 text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-500 sm:pl-6 dark:border-slate-700"
              onClick={() => openSettings('profile')}
            >
              <div className="w-10 h-10 shrink-0 rounded-full bg-slate-100 dark:bg-slate-700 flex items-center justify-center text-blue-700 dark:text-blue-400 group-hover:bg-blue-200 dark:group-hover:bg-slate-600 transition-colors">
                <AccountAvatar><UserCog size={24} /></AccountAvatar>
              </div>
              <div className="min-w-0">
                <p className="max-w-36 truncate text-sm font-bold text-slate-800 dark:text-slate-200 group-hover:text-blue-700 transition-colors sm:max-w-48">{userProfile?.name || currentUser?.displayName || currentUser?.email || 'Secretary'}</p>
                <p className="truncate text-xs text-slate-500 dark:text-slate-400">Secretary / Front Desk</p>
              </div>
            </button>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8 relative">
          <SetupNotice onOpenSettings={openSettings} />
          <SubscriptionNotice />
          <Outlet />
        </main>
      </div>

      <PortalSettingsModal isOpen={isSettingsOpen} initialTab={settingsSection} onClose={() => setIsSettingsOpen(false)} />
    </div>
  );
}
