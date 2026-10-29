import {reportClientFailure} from '../services/clientDiagnostics';
import AccountAvatar from '../components/ui/AccountAvatar';
import PortalSettingsModal from '../components/settings/PortalSettingsModal';
import MobileNavigation from '../components/ui/MobileNavigation';
import BrandLogo from '../components/ui/BrandLogo';
import { useState } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import NotificationCenter from '../components/notifications/NotificationCenter';
import { LayoutDashboard, History, ActivitySquare, ClipboardList, Calendar, FileCheck, LogOut, UserCircle, Settings, Pill } from 'lucide-react';

const navItems = [
  { path: '/patient', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/patient/appointments', label: 'Appointments', icon: Calendar },
  { path: '/patient/diagnosis', label: 'Clinical Diagnosis', icon: ActivitySquare },
  { path: '/patient/medications', label: 'Medications', icon: Pill },
  { path: '/patient/orders', label: 'Doctor\'s Orders', icon: ClipboardList },
  { path: '/patient/history', label: 'Visit History', icon: History },
  { path: '/patient/records', label: 'Records & Certificates', icon: FileCheck },
];

export default function PatientLayout() {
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
      reportClientFailure('PatientLayout',err);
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
              end={item.path === '/patient'}
              className={({ isActive }) => `
                flex items-center gap-3 px-4 py-2.5 rounded-lg transition-all duration-200 font-medium
                ${isActive
                  ? 'bg-blue-500/10 text-blue-600 dark:text-blue-400'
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
        <header className="portal-header h-20 bg-white dark:bg-slate-800/80 backdrop-blur-md border-b border-slate-100 dark:border-slate-700/60 flex items-center justify-end px-3 sm:px-6 z-10 gap-4">
          <div className="flex min-w-0 items-center gap-3 sm:gap-4">
            <NotificationCenter />
            <button type="button" aria-label="Open my profile" title="Profile and patient settings"
              className="group flex min-w-0 items-center gap-3 rounded-xl border-l py-1.5 pl-3 text-left focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-500 sm:pl-6 dark:border-slate-700"
              onClick={() => openSettings('profile')}
            >
              <div className="w-10 h-10 shrink-0 rounded-full bg-blue-100 dark:bg-slate-700 flex items-center justify-center text-blue-600 dark:text-blue-400 group-hover:bg-blue-200 dark:group-hover:bg-slate-600 transition-colors">
                <AccountAvatar><UserCircle size={24} /></AccountAvatar>
              </div>
              <div className="min-w-0">
                 <p className="max-w-36 truncate text-sm font-bold text-slate-800 dark:text-slate-200 group-hover:text-blue-600 transition-colors">{userProfile?.name || currentUser?.displayName || currentUser?.email || 'Patient'}</p>
                 <p className="text-xs text-slate-500 dark:text-slate-400">Patient portal</p>
              </div>
            </button>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8 relative">
          <Outlet />
        </main>
      </div>

      <PortalSettingsModal isOpen={isSettingsOpen} initialTab={settingsSection} onClose={() => setIsSettingsOpen(false)} />

    </div>
  );
}
