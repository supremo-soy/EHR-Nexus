import React, { useRef, useState, useCallback } from 'react';
import { Outlet, NavLink, useNavigate } from 'react-router-dom';
import { useToast } from '../components/ui/ToastProvider';
import { useAuth } from '../context/AuthContext';
import { useNotifications } from '../hooks/useNotifications';
import Modal from '../components/ui/Modal';
import { updateProfile as updateFirebaseAuthProfile } from 'firebase/auth';
import { auth } from '../lib/firebase';
import { 
  LayoutDashboard, 
  Users, 
  FileText, 
  Calendar, 
  FlaskConical, 
  Settings, 
  LogOut,
  Bell,
  Search,
  FileSignature,
  X,
  UserCircle,
  Moon,
  Sun,
  Activity,
  MessageSquare,
  PenLine,
  UserPlus
} from 'lucide-react';
import SignaturePad from '../components/SignaturePad';

const navItems = [
  { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/dashboard/patients', label: 'Patients', icon: Users },
  { path: '/dashboard/consultations', label: 'Consultations', icon: FileText },
  { path: '/dashboard/orders', label: 'Clinical Orders', icon: FileSignature },
  { path: '/dashboard/laboratories', label: 'Diagnostics', icon: FlaskConical },
  { path: '/dashboard/appointments', label: 'Scheduling', icon: Calendar },
  { path: '/dashboard/staff', label: 'Staff Management', icon: UserPlus },
];

export default function DashboardLayout() {
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { currentUser, userRole, logout } = useAuth();
  const searchInputRef = useRef(null);
  
  React.useEffect(() => {
    if (userRole === 'Healthcare Worker') {
      const path = window.location.pathname;
      if (path === '/dashboard' || path === '/dashboard/' || path.startsWith('/dashboard/patients') || path.startsWith('/dashboard/consultations') || path.startsWith('/dashboard/orders') || path.startsWith('/dashboard/appointments')) {
        navigate('/dashboard/laboratories', { replace: true });
      }
    }
  }, [userRole, navigate]);
  
  const { notifications, unreadCount, markAsRead, markAllRead } = useNotifications();
  const [searchQuery, setSearchQuery] = useState('');
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [isNotificationsOpen, setIsNotificationsOpen] = useState(false);
  const [isProfileOpen, setIsProfileOpen] = useState(false);
  const [showSignaturePad, setShowSignaturePad] = useState(false);
  const [pendingSignatureDataUrl, setPendingSignatureDataUrl] = useState(null);
  const [pendingSignatureFile, setPendingSignatureFile] = useState(null);

  const [patients, setPatients] = useState([]);
  const [profileData, setProfileData] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [affiliations, setAffiliations] = useState([]);

  React.useEffect(() => {
    if (isProfileOpen && profileData?.affiliations) {
      setAffiliations(profileData.affiliations);
    } else if (isProfileOpen) {
      setAffiliations([]);
    }
  }, [isProfileOpen, profileData]);

  // Dark mode state
  const [isDarkMode, setIsDarkMode] = useState(() => {
    if (typeof window !== 'undefined') {
      return document.documentElement.classList.contains('dark');
    }
    return false;
  });

  const toggleDarkMode = () => {
    setIsDarkMode(!isDarkMode);
    if (!isDarkMode) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  };

  React.useEffect(() => {
    // Dynamically fetch real patients and profile
    let isMounted = true;
    import('../services/api').then(({ FrontendAPI }) => {
      FrontendAPI.getPatients().then(res => {
        if (isMounted) setPatients(res);
      });
      if (currentUser?.email) {
        FrontendAPI.getProfile(currentUser.email).then(res => {
          if (isMounted) setProfileData(res);
        });
      }
      FrontendAPI.getDashboardData().then(res => {
        if (isMounted && res.alerts) setAlerts(res.alerts);
      });
    });
    return () => { isMounted = false };
  }, [currentUser]);

  const filteredPatients = patients.filter(p => 
    String(p.name || '').toLowerCase().includes(searchQuery.toLowerCase()) || 
    String(p.id || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
    String(p.firstName || '').toLowerCase().includes(searchQuery.toLowerCase()) ||
    String(p.lastName || '').toLowerCase().includes(searchQuery.toLowerCase())
  );
  const getInitials = () => {
    const nameToUse = profileData?.name || currentUser?.displayName || currentUser?.email || 'DR';
    return nameToUse.replace('Dr. ', '').split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase();
  };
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
    <div className="flex h-screen bg-[#F8FAFC] dark:bg-slate-900 transition-colors duration-300">
      <aside className="w-64 bg-white dark:bg-slate-800 border-r border-slate-100 dark:border-slate-700 flex flex-col shadow-sm z-10 transition-colors duration-300">
        <div className="p-6 flex items-center gap-2 border-b border-slate-100 dark:border-slate-700">
          <div className="w-8 h-8 bg-primary rounded-lg flex items-center justify-center text-white shadow-sm">
            <Activity size={20} strokeWidth={2.5} />
          </div>
          <span className="text-xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">EHR <span className="text-primary">Nexus</span></span>
        </div>
        
        <nav className="flex-1 px-4 py-6 space-y-1 overflow-y-auto">
          {navItems.filter(item => {
            if (userRole === 'Healthcare Worker') {
              return item.path === '/dashboard/laboratories';
            }
            return true;
          }).map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/dashboard'}
              className={({ isActive }) => `
                flex items-center gap-3 px-4 py-2.5 rounded-lg transition-all duration-200 font-medium
                ${isActive 
                  ? 'bg-primary/10 text-primary' 
                  : 'text-slate-500 dark:text-slate-400 hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700 hover:text-slate-800 dark:text-slate-100 dark:hover:text-slate-200'}
              `}
            >
              <item.icon size={20} />
              {item.label}
            </NavLink>
          ))}
        </nav>
        
        <div className="p-4 border-t border-slate-100 dark:border-slate-700">
          <button 
            onClick={() => setIsSettingsOpen(true)}
            className="flex items-center gap-3 px-4 py-3 text-slate-500 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-100 w-full rounded-xl transition-colors font-medium hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700"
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

      <div className="flex-1 flex flex-col h-screen overflow-hidden">
        <header className="h-20 bg-white dark:bg-slate-800/80 dark:bg-slate-800/80 backdrop-blur-md border-b border-slate-100 dark:border-slate-700 flex items-center justify-between px-8 z-10 transition-colors duration-300">
          <div className="relative w-96 group">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 group-focus-within:text-primary transition-colors" size={20} />
            <input 
              ref={searchInputRef}
              id="global-search-input"
              type="text" 
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setIsSearchOpen(true);
              }}
              onFocus={() => setIsSearchOpen(true)}
              onBlur={() => setTimeout(() => setIsSearchOpen(false), 200)}
              placeholder="Search patients, results, ID..." 
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 dark:bg-slate-800/50 border border-transparent dark:border-slate-700/50 rounded-xl focus:bg-white dark:bg-slate-800 dark:focus:bg-slate-800 focus:border-primary/30 dark:focus:border-primary/50 focus:ring-4 focus:ring-primary/10 dark:focus:ring-primary/20 outline-none transition-all placeholder:text-slate-400 dark:text-slate-200"
            />
            {isSearchOpen && searchQuery && (
              <div className="absolute top-full left-0 w-full mt-2 bg-white dark:bg-slate-800 border border-slate-100 dark:border-slate-700/60 rounded-xl shadow-lg z-50 overflow-hidden">
                {filteredPatients.length > 0 ? (
                  <div className="py-2">
                    {filteredPatients.map(patient => (
                      <button 
                        key={patient.id}
                        className="w-full text-left px-4 py-3 hover:bg-slate-50 dark:bg-slate-800/50 flex flex-col transition-colors border-b border-slate-50 last:border-0"
                        onClick={() => {
                          setSearchQuery('');
                          setIsSearchOpen(false);
                          navigate(`/workspace/${patient.id}`);
                        }}
                      >
                        <span className="font-bold text-slate-800 dark:text-slate-100">{patient.name || `${patient.firstName} ${patient.lastName}`}</span>
                        <span className="text-xs text-slate-500 dark:text-slate-400">ID: {patient.id?.substring(0,8) || 'N/A'} • DOB: {patient.dob || 'N/A'}</span>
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
            <button 
              onClick={toggleDarkMode}
              className="relative p-2 text-slate-400 dark:text-slate-300 hover:text-slate-600 dark:text-slate-300 dark:hover:text-white transition-colors rounded-full hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700"
              title="Toggle Dark Mode"
            >
              {isDarkMode ? <Sun size={24} /> : <Moon size={24} />}
            </button>
            <button 
              onClick={() => setIsNotificationsOpen(!isNotificationsOpen)}
              className="relative p-2 text-slate-400 dark:text-slate-300 hover:text-slate-600 dark:text-slate-300 dark:hover:text-white transition-colors rounded-full hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700"
            >
              <Bell size={24} />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 w-5 h-5 bg-danger rounded-full ring-2 ring-white dark:ring-slate-800 text-[10px] text-white flex items-center justify-center font-bold">
                  {unreadCount}
                </span>
              )}
            </button>
            <div 
              className="flex items-center gap-3 border-l pl-6 cursor-pointer group"
              onClick={() => setIsProfileOpen(true)}
            >
              <div className="w-10 h-10 rounded-full bg-primary/10 flex items-center justify-center text-primary font-bold group-hover:bg-primary/20 transition-colors">
                {getInitials()}
              </div>
              <div className="hidden md:block text-left">
                <p className="text-sm font-bold text-slate-800 dark:text-slate-100 group-hover:text-primary transition-colors">{profileData?.name || currentUser?.displayName || currentUser?.email || 'Unknown User'}</p>
                <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">{profileData?.specialty || 'Attending Physician'}</p>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-8 relative">
          <Outlet />
        </main>
      </div>

      {/* Notifications Dropdown */}
      {isNotificationsOpen && (
        <div className="absolute top-20 right-8 w-80 bg-white dark:bg-slate-800 rounded-2xl shadow-2xl border border-slate-100 dark:border-slate-700/60 z-50 overflow-hidden animate-in fade-in slide-in-from-top-4 duration-200">
          <div className="p-4 border-b border-slate-100 dark:border-slate-700/60 bg-slate-50 dark:bg-slate-800/50 flex justify-between items-center">
            <h3 className="font-bold text-slate-800 dark:text-slate-100">System Notifications</h3>
            <button onClick={() => setIsNotificationsOpen(false)} className="text-slate-400 hover:text-slate-600 dark:text-slate-300"><X size={16}/></button>
          </div>
          <div className="divide-y divide-slate-100 max-h-96 overflow-y-auto">
            {notifications.length > 0 ? (
              notifications.map((n) => (
                <div 
                  key={n.id} 
                  onClick={() => markAsRead(n.id)}
                  className={`p-4 hover:bg-slate-50 dark:bg-slate-800/50 transition-colors cursor-pointer border-l-4 ${
                    n.read ? 'border-l-transparent opacity-60' : 'border-l-primary font-semibold'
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
            <button onClick={markAllRead} className="text-sm text-primary font-bold hover:text-primary/80">Mark all as read</button>
          </div>
        </div>
      )}

      {/* Profile Modal */}
      <Modal isOpen={isProfileOpen} onClose={() => setIsProfileOpen(false)} title="Doctor Profile" width="max-w-md">
        <form className="p-6" onSubmit={async (e) => {
          e.preventDefault();
          const formData = new FormData(e.target);
          const updatedProfile = {
            name: formData.get('name'),
            email: currentUser?.email,
            specialty: formData.get('specialty'),
            license: formData.get('license'),
            extension: formData.get('extension')
          };
          if (userRole === 'Doctor') {
            updatedProfile.affiliations = affiliations;
            updatedProfile.prcNumber = formData.get('prcNumber');
            updatedProfile.ptrNumber = formData.get('ptrNumber');

            // Handle signature from the SignaturePad (draw → base64 or upload → file)
            const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:5000/api/v1';
            const token = await auth.currentUser.getIdToken();

            if (pendingSignatureFile) {
              // User uploaded an image file via the Upload tab
              const uploadData = new FormData();
              uploadData.append('file', pendingSignatureFile);
              try {
                const uploadRes = await fetch(`${BASE_URL}/upload/`, {
                  method: 'POST',
                  headers: { 'Authorization': `Bearer ${token}` },
                  body: uploadData
                });
                if (uploadRes.ok) {
                  const result = await uploadRes.json();
                  updatedProfile.signatureUrl = result.url;
                }
              } catch (uploadErr) {
                console.error('Signature upload failed', uploadErr);
                addToast('Failed to upload signature image.', 'error');
              }
            } else if (pendingSignatureDataUrl && pendingSignatureDataUrl.startsWith('data:')) {
              // User drew a signature — convert base64 canvas to a Blob and upload it
              try {
                const response = await fetch(pendingSignatureDataUrl);
                const blob = await response.blob();
                const file = new File([blob], 'signature_drawn.png', { type: 'image/png' });
                const uploadData = new FormData();
                uploadData.append('file', file);
                const uploadRes = await fetch(`${BASE_URL}/upload/`, {
                  method: 'POST',
                  headers: { 'Authorization': `Bearer ${token}` },
                  body: uploadData
                });
                if (uploadRes.ok) {
                  const result = await uploadRes.json();
                  updatedProfile.signatureUrl = result.url;
                }
              } catch (uploadErr) {
                console.error('Drawn signature upload failed', uploadErr);
                addToast('Failed to save drawn signature.', 'error');
              }
            } else if (profileData?.signatureUrl) {
              // No change — keep existing signature
              updatedProfile.signatureUrl = profileData.signatureUrl;
            }
          }
          try {
            const { FrontendAPI } = await import('../services/api');
            const res = await FrontendAPI.updateProfile(updatedProfile);
            
            if (auth.currentUser && updatedProfile.name) {
              await updateFirebaseAuthProfile(auth.currentUser, {
                displayName: updatedProfile.name
              });
            }
            
            setProfileData(res.profile);
            setIsProfileOpen(false);
            setShowSignaturePad(false);
            setPendingSignatureDataUrl(null);
            setPendingSignatureFile(null);
            addToast('Profile updated successfully', 'success');
          } catch (err) {
            addToast('Failed to update profile', 'error');
          }
        }}>
          <div className="flex flex-col items-center mb-6">
            <div className="w-24 h-24 rounded-full bg-primary/10 flex items-center justify-center text-primary mb-4">
              <UserCircle size={48} />
            </div>
            <h2 className="text-xl font-bold text-slate-800 dark:text-slate-100">{profileData?.name || currentUser?.displayName || currentUser?.email || 'Unknown User'}</h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">{profileData?.specialty || 'Internal Medicine'} • License: {profileData?.license || 'MD-49281'}</p>
          </div>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Full Name</label>
              <input type="text" name="name" defaultValue={profileData?.name || currentUser?.displayName || ''} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary/50" />
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Specialty</label>
              <input type="text" name="specialty" defaultValue={profileData?.specialty || 'Internal Medicine'} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary/50" />
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">License Number</label>
              <input type="text" name="license" defaultValue={profileData?.license || 'MD-49281'} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary/50" />
            </div>
            <div>
              <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">Ext Number</label>
              <input type="text" name="extension" defaultValue={profileData?.extension || 'x102'} className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary/50" />
            </div>
            {userRole === 'Doctor' && (
              <div className="pt-4 border-t border-slate-100 dark:border-slate-700/60">
                <div className="grid grid-cols-2 gap-4 mb-4">
                  <div>
                    <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">PRC Number</label>
                    <input type="text" name="prcNumber" defaultValue={profileData?.prcNumber || ''} placeholder="e.g. 0123456" className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary/50" />
                  </div>
                  <div>
                    <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-1">PTR Number</label>
                    <input type="text" name="ptrNumber" defaultValue={profileData?.ptrNumber || ''} placeholder="e.g. 7654321" className="w-full px-3 py-2 border border-slate-200 dark:border-slate-700 rounded-lg outline-none focus:border-primary/50" />
                  </div>
                </div>
                
                <div className="mb-4">
                  <label className="block text-sm font-bold text-slate-700 dark:text-slate-200 mb-2">Digital Signature</label>
                  
                  {/* Preview existing or pending signature */}
                  {(pendingSignatureDataUrl || profileData?.signatureUrl) && (
                    <div className="mb-3 p-3 bg-slate-50 dark:bg-slate-900/40 border border-slate-200 dark:border-slate-700 rounded-xl flex justify-center">
                      <img
                        src={pendingSignatureDataUrl || (profileData?.signatureUrl?.startsWith('http') ? profileData.signatureUrl : `http://localhost:5000${profileData?.signatureUrl?.startsWith('/') ? '' : '/'}${profileData?.signatureUrl}`)}
                        alt="Signature"
                        className="h-14 object-contain"
                      />
                    </div>
                  )}

                  {showSignaturePad ? (
                    <SignaturePad
                      existingUrl={pendingSignatureDataUrl || (profileData?.signatureUrl ? (profileData.signatureUrl.startsWith('http') ? profileData.signatureUrl : `http://localhost:5000${profileData.signatureUrl.startsWith('/') ? '' : '/'}${profileData.signatureUrl}`) : null)}
                      onSave={(dataUrl, file) => {
                        setPendingSignatureDataUrl(dataUrl);
                        setPendingSignatureFile(file);
                        setShowSignaturePad(false);
                      }}
                      onCancel={() => setShowSignaturePad(false)}
                    />
                  ) : (
                    <button
                      type="button"
                      onClick={() => setShowSignaturePad(true)}
                      className="flex items-center gap-2 w-full px-4 py-3 border-2 border-dashed border-slate-300 dark:border-slate-600 rounded-xl text-sm font-bold text-slate-600 dark:text-slate-300 hover:border-primary hover:text-primary hover:bg-primary/5 transition-all"
                    >
                      <PenLine size={18} />
                      {pendingSignatureDataUrl || profileData?.signatureUrl ? 'Update Signature' : 'Add Signature (Draw or Upload)'}
                    </button>
                  )}
                </div>
                
                <div className="flex justify-between items-center mb-2">
                  <h3 className="text-sm font-bold text-slate-700 dark:text-slate-200">Affiliations</h3>
                  <button type="button" onClick={() => setAffiliations([...affiliations, { id: Date.now(), name: '', type: 'Hospital', startTime: '09:00', endTime: '17:00' }])} className="text-xs font-bold text-primary hover:text-primary/80">+ Add Affiliation</button>
                </div>
                <div className="space-y-3 max-h-48 overflow-y-auto pr-1 mb-4">
                  {affiliations.map((aff, index) => (
                    <div key={aff.id || index} className="p-3 border border-slate-200 dark:border-slate-700 rounded-lg bg-slate-50 dark:bg-slate-800/50">
                      <div className="flex justify-between mb-2">
                        <input type="text" placeholder="Clinic / Hospital Name" value={aff.name} onChange={(e) => { const newAff = [...affiliations]; newAff[index].name = e.target.value; setAffiliations(newAff); }} className="w-full px-2 py-1 text-sm border border-slate-200 dark:border-slate-600 rounded mr-2 dark:bg-slate-700 dark:text-white" />
                        <select value={aff.type} onChange={(e) => { const newAff = [...affiliations]; newAff[index].type = e.target.value; setAffiliations(newAff); }} className="px-2 py-1 text-sm border border-slate-200 dark:border-slate-600 rounded dark:bg-slate-700 dark:text-white">
                          <option>Hospital</option>
                          <option>Clinic</option>
                        </select>
                        <button type="button" onClick={() => setAffiliations(affiliations.filter((_, i) => i !== index))} className="ml-2 text-slate-400 hover:text-danger"><X size={16} /></button>
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <div>
                          <label className="text-[10px] font-bold text-slate-500 uppercase">Start Time</label>
                          <input type="time" value={aff.startTime} onChange={(e) => { const newAff = [...affiliations]; newAff[index].startTime = e.target.value; setAffiliations(newAff); }} className="w-full px-2 py-1 text-sm border border-slate-200 dark:border-slate-600 rounded dark:bg-slate-700 dark:text-white" />
                        </div>
                        <div>
                          <label className="text-[10px] font-bold text-slate-500 uppercase">End Time</label>
                          <input type="time" value={aff.endTime} onChange={(e) => { const newAff = [...affiliations]; newAff[index].endTime = e.target.value; setAffiliations(newAff); }} className="w-full px-2 py-1 text-sm border border-slate-200 dark:border-slate-600 rounded dark:bg-slate-700 dark:text-white" />
                        </div>
                      </div>
                    </div>
                  ))}
                  {affiliations.length === 0 && <p className="text-xs text-slate-500 text-center py-2">No affiliations added.</p>}
                </div>


              </div>
            )}
            <button type="submit" className="w-full mt-4 py-2 bg-primary text-white font-bold rounded-xl hover:bg-primary/90 transition-colors">
              Save Changes
            </button>
          </div>
        </form>
      </Modal>

      {/* Settings Modal */}
      <Modal isOpen={isSettingsOpen} onClose={() => setIsSettingsOpen(false)} title="Clinical Settings" width="max-w-md">
        <div className="p-6 space-y-6">
          <div>
            <h3 className="font-bold text-slate-800 dark:text-slate-100 mb-3">Diagnostic Engine Preferences</h3>
            <label className="flex items-center justify-between p-3 border border-slate-200 dark:border-slate-700 rounded-lg cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50">
              <span className="text-sm font-medium text-slate-700 dark:text-slate-200">Auto-suggest Treatments</span>
              <input type="checkbox" defaultChecked className="h-4 w-4 text-primary rounded" />
            </label>
            <label className="flex items-center justify-between p-3 border border-slate-200 dark:border-slate-700 rounded-lg mt-2 cursor-pointer hover:bg-slate-50 dark:bg-slate-800/50">
              <span className="text-sm font-medium text-slate-700 dark:text-slate-200">Highlight Critical Labs</span>
              <input type="checkbox" defaultChecked className="h-4 w-4 text-primary rounded" />
            </label>
          </div>
          <div>
            <h3 className="font-bold text-slate-800 dark:text-slate-100 mb-3">Security</h3>
            <button className="w-full py-2 bg-slate-100 text-slate-700 dark:text-slate-200 font-bold rounded-xl hover:bg-slate-200 transition-colors">
              Manage E-Prescribing PIN
            </button>
          </div>
        </div>
      </Modal>

    </div>
  );
}
