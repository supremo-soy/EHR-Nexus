import {reportClientFailure} from '../services/clientDiagnostics';
import AccountAvatar from '../components/ui/AccountAvatar';
import { useState } from 'react';
import PortalSettingsModal from '../components/settings/PortalSettingsModal';
import MobileNavigation from '../components/ui/MobileNavigation';
import BrandLogo from '../components/ui/BrandLogo';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import NotificationCenter from '../components/notifications/NotificationCenter';
import { LayoutDashboard, Settings, LogOut, ShieldCheck, Users, ShieldAlert, Building2, CreditCard } from 'lucide-react';

const navItems = [
  { path: '/admin', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/admin/clinics', label: 'Clinics', icon: Building2 },
  { path: '/admin/subscriptions', label: 'Subscriptions', icon: CreditCard },
  { path: '/admin/users', label: 'User Management', icon: Users },
  { path: '/admin/audit-logs', label: 'Audit Logs', icon: ShieldAlert },
];

export default function AdminLayout() {
  const navigate = useNavigate();
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const { addToast } = useToast();
  const { currentUser, logout } = useAuth();


  const handleLogout = () => {
    logout().then(() => {
      navigate('/');
      addToast('Successfully logged out.', 'success');
    }).catch(err => {
      reportClientFailure('AdminLayout',err);
      navigate('/');
    });
  };

  return (
    <div className="portal-frame flex h-screen bg-[#F8FAFC] dark:bg-slate-900 text-slate-800 dark:text-slate-100">
      <aside className="portal-sidebar z-10 hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-white text-slate-700 lg:flex dark:border-slate-600 dark:bg-slate-700 dark:text-slate-100">
        <div className="border-b border-slate-100 p-5 dark:border-slate-600">
          <BrandLogo className="w-full" />
          <p className="mt-3 text-xs font-semibold text-slate-500 dark:text-slate-200">System administration</p>
        </div>

        <nav className="flex-1 px-4 py-6 space-y-1 overflow-y-auto">
          {navItems.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/admin'}
              className={({ isActive }) => `
                flex items-center gap-3 px-4 py-2.5 rounded-lg transition-all duration-200 font-medium
                ${isActive
                  ? 'bg-blue-50 text-blue-700 dark:bg-blue-500/20 dark:text-blue-100'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-100 dark:hover:bg-slate-600'}
              `}
            >
              <item.icon size={20} />
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-slate-100 p-4 dark:border-slate-600">
          <div className="mb-3 flex items-center gap-2 px-4 py-2 text-xs text-slate-500 dark:text-slate-200"><ShieldCheck size={15} aria-hidden="true"/>Administrator access</div>
          <button type="button" onClick={() => setIsSettingsOpen(true)} className="mb-1 flex w-full items-center gap-3 rounded-xl px-4 py-3 font-medium text-slate-600 transition hover:bg-slate-100 dark:text-slate-100 dark:hover:bg-slate-600"><Settings size={20} aria-hidden="true" />Settings</button>
          <button
            onClick={handleLogout}
            className="mt-1 flex w-full items-center gap-3 rounded-xl px-4 py-3 font-medium text-red-600 transition-colors hover:bg-red-50 dark:text-red-200 dark:hover:bg-red-400/10"
          >
            <LogOut size={20} />
            Logout
          </button>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col h-dvh overflow-hidden">
        <MobileNavigation items={navItems} onLogout={handleLogout} onSettings={() => setIsSettingsOpen(true)} />
        <header className="portal-header h-20 bg-white dark:bg-slate-800/80 backdrop-blur-md border-b border-slate-100 dark:border-slate-700/60 flex items-center justify-between px-3 sm:px-6 z-10 shadow-xs">
          <div className="text-lg font-bold text-slate-800 dark:text-slate-100">Administration</div>

          <div className="flex items-center gap-2 sm:gap-4">

            <NotificationCenter />

            <div className="flex items-center gap-3 border-l dark:border-slate-700 pl-3">
              <div className="w-10 h-10 rounded-full bg-blue-100 dark:bg-slate-700 flex items-center justify-center text-blue-600 dark:text-blue-400 font-bold">
                <AccountAvatar>SA</AccountAvatar>
              </div>
              <div className="hidden md:block text-left">
                <p className="text-sm font-bold text-slate-800 dark:text-slate-200">{currentUser?.email || 'Administrator'}</p>
                <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">System Administrator</p>
              </div>
            </div>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8 relative">
          <Outlet />

        </main>
      </div>
      <PortalSettingsModal isOpen={isSettingsOpen} onClose={() => setIsSettingsOpen(false)} />
    </div>
  );
}
