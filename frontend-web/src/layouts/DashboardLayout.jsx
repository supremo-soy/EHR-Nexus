import {reportClientFailure} from '../services/clientDiagnostics';
import AccountAvatar from '../components/ui/AccountAvatar';
import PortalSettingsModal from '../components/settings/PortalSettingsModal';
import SetupNotice from '../components/ui/SetupNotice';
import SubscriptionNotice from '../components/ui/SubscriptionNotice';
import RequestState from '../components/ui/RequestState';
import MobileNavigation from '../components/ui/MobileNavigation';
import BrandLogo from '../components/ui/BrandLogo';
import React, { useRef, useState } from 'react';
import { Outlet, NavLink, useNavigate, useLocation } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import NotificationCenter from '../components/notifications/NotificationCenter';
import { FrontendAPI } from '../services/api';
import { formatClinicalAge, formatDateOfBirth } from '../utils/clinicalFormatters';
import { inAndroidApp } from '../utils/appShell';
import {
  LayoutDashboard,
  Users,
  FileText,
  Calendar,
  FlaskConical,
  Settings,
  LogOut,
  Search,
  FileSignature,
} from 'lucide-react';

const isSettingsPath = path => ['/dashboard/feedback', '/dashboard/staff'].includes(path);

// Done on a computer, so left out of the Android app's menu (see App.jsx doctorOnComputer).
const COMPUTER_ONLY = ['/dashboard/consultations', '/dashboard/laboratories', '/dashboard/requests'];
const appMenu = item => !(inAndroidApp() && COMPUTER_ONLY.includes(item.path));

const navItems = [
  { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/dashboard/patients', label: 'Patients', icon: Users },
  { path: '/dashboard/consultations', label: 'Consultations', icon: FileText },
  { path: '/dashboard/orders', label: 'Clinical Orders', icon: FileSignature },
  { path: '/dashboard/laboratories', label: 'Diagnostics', icon: FlaskConical },
  { path: '/dashboard/appointments', label: 'Appointments', icon: Calendar },
  { path: '/dashboard/availability', label: 'My availability', icon: Calendar },
  { path: '/dashboard/requests', label: 'Document Approvals', icon: FileSignature },
];

export default function DashboardLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const settingsActive = isSettingsPath(location.pathname);
  const { addToast } = useToast();
  const { currentUser, userRole, userProfile, logout } = useAuth();
  const searchInputRef = useRef(null);

  const [searchQuery, setSearchQuery] = useState('');
  const [isSearchOpen, setIsSearchOpen] = useState(false);

  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [settingsSection, setSettingsSection] = useState('appearance');
  const openSettings = (section = 'appearance') => { setSettingsSection(section); setIsSettingsOpen(true); };
  const [searchError, setSearchError] = useState(null);
  const [patients, setPatients] = useState([]);
  const [searchLoading, setSearchLoading] = useState(false);

  // The header search needs the patient list only while it is in use. Loading it on every
  // window focus re-read the whole list each time the user switched apps (Firestore read quota).
  const patientCache = React.useRef({ uid: null, at: 0, generation: 0, pending: false });
  const loadPatients = React.useCallback((force = false) => {
    const cache = patientCache.current, uid = currentUser?.uid;
    if (!uid) return;
    if (cache.uid !== uid) { cache.uid = uid; cache.at = 0; cache.generation++; cache.pending = false; setPatients([]); }
    if (cache.pending || (!force && Date.now() - cache.at < 120000)) return;
    const version = ++cache.generation; cache.pending = true; setSearchLoading(true);
    FrontendAPI.getPatients().then(res => {
      if (version === cache.generation && cache.uid === uid) { cache.at = Date.now(); setPatients(res); setSearchError(null); }
    }).catch(error => { if (version === cache.generation && cache.uid === uid) setSearchError(error); })
      .finally(() => { if (version === cache.generation) { cache.pending = false; setSearchLoading(false); } });
  }, [currentUser?.uid]);
  React.useEffect(() => {
    const cache = patientCache.current;
    // A change makes the list stale; a load already under way is discarded so an older response never wins.
    const stale = () => { const wasUsed = cache.pending || cache.at > 0; cache.at = 0; cache.generation++; cache.pending = false; if (wasUsed) loadPatients(true); };
    window.addEventListener('ehr-patients-changed', stale);
    return () => { window.removeEventListener('ehr-patients-changed', stale); cache.generation++; cache.pending = false; };
  }, [loadPatients]);
  React.useEffect(() => { if (isSearchOpen) loadPatients(); }, [isSearchOpen, loadPatients]);

  const filteredPatients = patients.filter(p =>
    String(p.name || '').toLowerCase().includes(searchQuery.toLowerCase()) ||

    String(p.firstName || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
    String(p.lastName || '').toLowerCase().includes(searchQuery.toLowerCase())
  );
  const getInitials = () => {
    const nameToUse = userProfile?.name || currentUser?.displayName || currentUser?.email || 'DR';
    return nameToUse.replace('Dr. ', '').split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase();
  };
  const handleLogout = () => {
    logout().then(() => {
      navigate('/');
      addToast('Successfully logged out.', 'success');
    }).catch(err => {
      reportClientFailure('DashboardLayout',err);
      navigate('/');
    });
  };

  return (
    <div className="portal-frame flex h-screen bg-[#F8FAFC] dark:bg-slate-900 transition-colors duration-300">
      <aside className="portal-sidebar hidden lg:flex shrink-0 w-64 bg-white dark:bg-slate-800 border-r border-slate-100 dark:border-slate-700 flex flex-col shadow-xs z-10 transition-colors duration-300">
        <div className="flex h-32 shrink-0 items-center justify-center px-6 border-b border-slate-100 dark:border-slate-700">
          <BrandLogo className="w-full max-w-52" />
        </div>

        <nav className="flex-1 px-4 py-6 space-y-2 overflow-y-auto">
          {navItems.filter(appMenu).map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/dashboard'}
              className={({ isActive }) => `
                flex items-center gap-4 px-4 py-3 rounded-xl transition-colors font-medium
                ${isActive
                  ? 'bg-primary/10 text-primary'
                  : 'text-slate-500 dark:text-slate-400 hover:bg-slate-50 dark:hover:bg-slate-700/50 hover:text-slate-800 dark:hover:text-slate-200'}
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
            className={`flex w-full items-center gap-3 rounded-xl px-4 py-3 font-medium transition-colors ${settingsActive ? 'bg-blue-50 text-blue-700 dark:bg-blue-900/20 dark:text-blue-300' : 'text-slate-500 hover:bg-slate-50 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-700/50 dark:hover:text-slate-100'}`}
          >
            <Settings size={20} />
            Settings
          </button>
          <button
            onClick={handleLogout}
            className="flex items-center gap-3 px-4 py-3 text-danger hover:bg-danger/10 w-full rounded-xl transition-colors font-medium mt-1"
          >
            <LogOut size={20} />
            Logout
          </button>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col h-dvh overflow-hidden">
        <MobileNavigation items={navItems.filter(appMenu)} onLogout={handleLogout} onSettings={() => openSettings()} />
        <header className="portal-header h-20 shrink-0 bg-white dark:bg-slate-800/80 backdrop-blur-md border-b border-slate-100 dark:border-slate-700 flex items-center justify-between px-3 sm:px-6 z-10 transition-colors duration-300">
          <div className="relative min-w-0 flex-1 max-w-96 group">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 group-focus-within:text-primary transition-colors" size={20} />
            <input
              ref={searchInputRef}
              id="global-search-input" aria-label="Search patient directory"
              type="text"
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setIsSearchOpen(true);
              }}
              onFocus={() => setIsSearchOpen(true)}
              onBlur={() => setTimeout(() => setIsSearchOpen(false), 200)}
              placeholder="Search patient name"
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 dark:bg-slate-800/50 border border-transparent dark:border-slate-700/50 rounded-xl focus:bg-white dark:bg-slate-800 dark:focus:bg-slate-800 focus:border-primary/30 dark:focus:border-primary/50 focus:ring-4 focus:ring-primary/10 dark:focus:ring-primary/20 outline-hidden transition-all placeholder:text-slate-400 dark:text-slate-200"
            />
            {isSearchOpen && searchQuery && (
              <div className="absolute top-full left-0 w-full mt-2 bg-white dark:bg-slate-800 border border-slate-100 dark:border-slate-700/60 rounded-xl shadow-lg z-50 overflow-hidden">
                {searchError ? <RequestState error={searchError} onRetry={() => loadPatients(true)} /> : searchLoading && !patients.length ? <p role="status" className="px-4 py-3 text-sm text-slate-500 dark:text-slate-400">Searching…</p> : filteredPatients.length > 0 ? (
                  <div className="py-2">
                    {filteredPatients.map(patient => (
                      <button
                        key={patient.id}
                        className="w-full text-left px-4 py-3 hover:bg-slate-50 dark:hover:bg-slate-700/50 flex flex-col transition-colors border-b border-slate-50 last:border-0"
                        onClick={() => {
                          setSearchQuery('');
                          setIsSearchOpen(false);
                          navigate(`/workspace/${patient.id}`);
                        }}
                      >
                        <span className="font-bold text-slate-800 dark:text-slate-100">{patient.name || `${patient.firstName} ${patient.lastName}`}</span>
                        <span className="text-xs text-slate-500 dark:text-slate-400">
                          {patient.gender ? `${patient.gender} • ` : ''}{formatClinicalAge(patient)}
                          {patient.dob && ` • DOB: ${formatDateOfBirth(patient.dob)}`}
                        </span>
                      </button>
                    ))}
                  </div>
                ) : (
                  <div className="px-4 py-6 text-center text-slate-500 dark:text-slate-400 text-sm">
                    No patients found matching "{searchQuery}"
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="flex items-center gap-6">
            <NotificationCenter />
            <button type="button" aria-label="Open my profile"
              className="flex items-center gap-3 border-l pl-6 cursor-pointer group"
              onClick={() => openSettings('profile')}
            >
              <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center text-primary font-bold group-hover:bg-primary/20 transition-colors">
                <AccountAvatar>{getInitials()}</AccountAvatar>
              </div>
              <div className="hidden md:block text-left">
                <p className="text-sm font-bold text-slate-800 dark:text-slate-100 group-hover:text-primary transition-colors">{userProfile?.name || currentUser?.displayName || currentUser?.email || 'Unknown User'}</p>
                <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">{userRole === 'Doctor' ? userProfile?.specialty || 'Doctor' : userRole || 'Care workspace'}</p>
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

      <PortalSettingsModal isOpen={isSettingsOpen} onClose={() => setIsSettingsOpen(false)} initialTab={settingsSection} />

    </div>
  );
}
