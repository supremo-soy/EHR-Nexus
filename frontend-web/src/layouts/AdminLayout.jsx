import RequestState from '../components/ui/RequestState';
import MobileNavigation from '../components/ui/MobileNavigation';
import BrandLogo from '../components/ui/BrandLogo';
import React, { useState } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import { useNotifications } from '../hooks/useNotifications';
import { LayoutDashboard, Users, LogOut, ShieldCheck, Server, ShieldAlert, Moon, Sun, Bell, X } from 'lucide-react';

const navItems = [
  { path: '/admin', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/admin/users', label: 'User Management', icon: Users },
  { path: '/admin/feedback', label: 'AI Feedback Review', icon: ShieldCheck },
  { path: '/admin/audit-logs', label: 'Audit Logs', icon: ShieldAlert },
];

export default function AdminLayout() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { currentUser, logout } = useAuth();
  const { error: notificationError, refresh: refreshNotifications, notifications, unreadCount, markAsRead, markAllRead } = useNotifications();
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);

  // Dark mode state
  const [isDarkMode, setIsDarkMode] = useState(() => {
    if (typeof window !== 'undefined') {
      return document.documentElement.classList.contains('dark') || localStorage.getItem('theme') === 'dark';
    }
    return false;
  });

  const toggleDarkMode = () => {
    setIsDarkMode(!isDarkMode);
    if (!isDarkMode) {
      document.documentElement.classList.add('dark');
      localStorage.setItem('theme', 'dark');
    } else {
      document.documentElement.classList.remove('dark');
      localStorage.setItem('theme', 'light');
    }
  };

  React.useEffect(() => {
    const isDark = localStorage.getItem('theme') === 'dark' ||
                   (!('theme' in localStorage) && window.matchMedia('(prefers-color-scheme: dark)').matches);
    if (isDark) {
      document.documentElement.classList.add('dark');
      setIsDarkMode(true);
    } else {
      document.documentElement.classList.remove('dark');
      setIsDarkMode(false);
    }
  }, []);

  const handleLogout = () => {
    logout().then(() => {
      navigate('/');
      addToast('Successfully logged out.', 'success');
    }).catch(err => {
      console.error(err);
      navigate('/');
    });
  };

  return (
    <div className="flex h-screen bg-[#F8FAFC] dark:bg-slate-900 text-slate-800 dark:text-slate-100">
      <aside className="hidden lg:flex shrink-0 w-64 bg-slate-900 border-r border-slate-850 flex flex-col shadow-xl z-10 text-white">
        <div className="p-5 border-b border-slate-800">
          <BrandLogo className="w-full" />
          <p className="mt-3 text-xs font-semibold text-slate-300">System administration</p>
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
                  ? 'bg-blue-600 text-white shadow-md'
                  : 'text-slate-400 hover:bg-slate-800 hover:text-white'}
              `}
            >
              <item.icon size={20} />
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-800">
          <div className="mb-4 px-4 py-2 bg-slate-800 rounded-lg flex items-center gap-3">
             <Server size={16} className="text-emerald-400" />
             <div className="text-xs font-medium">
               <div className="text-slate-300">API Status</div>
               <div className="text-emerald-400">Online & Stable</div>
             </div>
          </div>
          <button
            onClick={handleLogout}
            className="flex items-center gap-3 px-4 py-3 text-red-400 hover:bg-red-400/10 w-full rounded-xl transition-colors font-medium mt-1"
          >
            <LogOut size={20} />
            Logout
          </button>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col h-dvh overflow-hidden">
        <MobileNavigation items={navItems} onLogout={handleLogout} />
        <header className="h-20 bg-white dark:bg-slate-800/80 dark:bg-slate-800/80 backdrop-blur-md border-b border-slate-100 dark:border-slate-700/60 flex items-center justify-between px-3 sm:px-6 z-10 shadow-sm">
          <div className="text-lg font-bold text-slate-800 dark:text-slate-100">IT Administration Portal</div>

          <div className="flex items-center gap-6">
            <button
              onClick={toggleDarkMode}
              className="p-2 text-slate-400 hover:text-slate-600 dark:text-slate-300 dark:hover:text-slate-200 transition-colors rounded-full hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-750"
              aria-label="Toggle theme" title="Toggle theme"
            >
              {isDarkMode ? <Sun size={24} /> : <Moon size={24} />}
            </button>

            <button
              onClick={() => setIsNotificationsOpen(!isNotificationsOpen)}
              className="p-2 text-slate-400 hover:text-slate-600 dark:text-slate-300 dark:hover:text-slate-200 transition-colors rounded-full hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-750 relative"
              aria-label="Notifications" title="Notifications"
            >
              <Bell size={24} />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 w-5 h-5 bg-red-500 rounded-full ring-2 ring-white dark:ring-slate-800 text-[10px] text-white flex items-center justify-center font-bold">
                  {unreadCount}
                </span>
              )}
            </button>

            <div className="flex items-center gap-3 border-l dark:border-slate-700 pl-6">
              <div className="w-10 h-10 rounded-full bg-blue-100 dark:bg-slate-750 flex items-center justify-center text-blue-600 dark:text-blue-400 font-bold">
                SA
              </div>
              <div className="hidden md:block text-left">
                <p className="text-sm font-bold text-slate-800 dark:text-slate-200">{currentUser?.email || 'admin@ehrnexus.com'}</p>
                <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">System Administrator</p>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8 relative">
          <Outlet />

          {/* Notifications Dropdown */}
          {isNotificationsOpen && (
            <div className="absolute top-4 right-2 sm:right-8 w-[min(20rem,calc(100vw-1rem))] bg-white dark:bg-slate-800 rounded-2xl shadow-2xl border border-slate-100 dark:border-slate-700/60 z-50 overflow-hidden animate-in fade-in slide-in-from-top-4 duration-200">
              <div className="p-4 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50 dark:bg-slate-800/50 flex justify-between items-center">
                <h3 className="font-bold text-slate-800 dark:text-slate-100">System Notifications</h3>
                <button aria-label="Close notifications" onClick={() => setIsNotificationsOpen(false)} className="text-slate-400 hover:text-slate-600 dark:text-slate-300"><X size={16}/></button>
              </div>
              <div className="divide-y divide-slate-100 dark:divide-slate-700 max-h-96 overflow-y-auto">
                {notificationError ? <RequestState error={notificationError} onRetry={refreshNotifications} /> : notifications.length > 0 ? (
                  notifications.map((n) => (
                    <div
                      key={n.id}
                      role="button" tabIndex={0} onKeyDown={event => { if (['Enter', ' '].includes(event.key)) { event.preventDefault(); markAsRead(n.id); } }} onClick={() => markAsRead(n.id)}
                      className={`p-4 hover:bg-slate-50 dark:hover:bg-slate-700/30 transition-colors cursor-pointer border-l-4 ${
                        n.read ? 'border-l-transparent opacity-60' : 'border-l-blue-500 font-semibold'
                      }`}
                    >
                      <p className="text-sm text-slate-800 dark:text-slate-100">{n.title}</p>
                      <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">{n.message}</p>
                    </div>
                  ))
                ) : (
                  <div className="p-8 text-center text-slate-400 text-sm">No new notifications</div>
                )}
              </div>
              <div className="p-3 border-t border-slate-100 dark:border-slate-700/60 text-center">
                <button onClick={markAllRead} className="text-sm text-blue-500 font-bold hover:text-blue-600">Mark all as read</button>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
