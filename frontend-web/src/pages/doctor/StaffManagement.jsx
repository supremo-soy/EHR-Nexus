import { useState, useEffect, useMemo, useCallback } from 'react';
import { useToast } from '../../components/ui/ToastProvider';
import { FrontendAPI } from '../../services/api';
import { UserPlus, Users, Mail, Lock, Building } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export default function StaffManagement() {
  const { addToast } = useToast();
  const { userProfile } = useAuth();
  const [formData, setFormData] = useState({ f_name: '', m_name: '', l_name: '', email: '', password: '', clinic: '' });
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [secretaries, setSecretaries] = useState([]);
  const [isLoadingSecretaries, setIsLoadingSecretaries] = useState(true);


  const fetchSecretaries = useCallback(async () => {
    setIsLoadingSecretaries(true);
    try {
      const data = await FrontendAPI.getSecretaries();
      setSecretaries(data);
    } catch (err) {
      console.error(err);
      addToast('Failed to load secretaries', 'error');
    } finally {
      setIsLoadingSecretaries(false);
    }
  }, [addToast]);
  useEffect(() => {
    fetchSecretaries();
  }, [fetchSecretaries]);

  const affiliations = useMemo(() => userProfile?.affiliations || [], [userProfile?.affiliations]);
  
  useEffect(() => {
    if (!formData.clinic && affiliations.length > 0) {
      setFormData(prev => ({...prev, clinic: affiliations[0].name}));
    }
  }, [affiliations, formData.clinic]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.f_name || !formData.l_name || !formData.email || !formData.password) {
      addToast('Please fill out all required fields', 'error');
      return;
    }

    try {
      setIsSubmitting(true);
      await FrontendAPI.createSecretary(formData);
      addToast('Secretary account created successfully!', 'success');
      setFormData({ f_name: '', m_name: '', l_name: '', email: '', password: '', clinic: affiliations.length > 0 ? affiliations[0].name : '' });
      fetchSecretaries();
    } catch {
      addToast('Failed to create secretary account. Email might already exist.', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl mx-auto">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Staff Management</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Create and manage your clinic staff</p>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-800/50 rounded-2xl border border-slate-200 dark:border-slate-700/50 overflow-hidden shadow-sm">
        <div className="p-6 border-b border-slate-200 dark:border-slate-700/50 flex items-center gap-3">
          <div className="p-2 bg-indigo-50 dark:bg-indigo-500/10 rounded-lg">
            <UserPlus className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-800 dark:text-slate-100">Create Secretary Account</h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">Add a new secretary to manage your appointments.</p>
          </div>
        </div>

        <div className="p-6">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  First Name *
                </label>
                <input
                  type="text"
                  required
                  value={formData.f_name}
                  onChange={(e) => setFormData({ ...formData, f_name: e.target.value })}
                  className="w-full px-4 py-2 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 dark:text-slate-200 transition-colors"
                  placeholder="Jane"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  M.I.
                </label>
                <input
                  type="text"
                  maxLength={1}
                  value={formData.m_name}
                  onChange={(e) => setFormData({ ...formData, m_name: e.target.value })}
                  className="w-full px-4 py-2 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 dark:text-slate-200 transition-colors"
                  placeholder="M"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Last Name *
                </label>
                <input
                  type="text"
                  required
                  value={formData.l_name}
                  onChange={(e) => setFormData({ ...formData, l_name: e.target.value })}
                  className="w-full px-4 py-2 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 dark:text-slate-200 transition-colors"
                  placeholder="Doe"
                />
              </div>
            </div>

            {affiliations.length > 1 && (
              <div>
                <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Clinic Assignment *
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                    <Building className="h-5 w-5 text-slate-400" />
                  </div>
                  <select
                    required
                    value={formData.clinic}
                    onChange={(e) => setFormData({ ...formData, clinic: e.target.value })}
                    className="pl-10 w-full px-4 py-2 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 dark:text-slate-200 transition-colors appearance-none"
                  >
                    {affiliations.map((aff, idx) => (
                      <option key={idx} value={aff.name}>{aff.name}</option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Email Address
              </label>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                  <Mail className="h-5 w-5 text-slate-400" />
                </div>
                <input
                  type="email"
                  required
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  className="pl-10 w-full px-4 py-2 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 dark:text-slate-200 transition-colors"
                  placeholder="secretary@clinic.com"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                Password
              </label>
              <div className="relative">
                <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                  <Lock className="h-5 w-5 text-slate-400" />
                </div>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={formData.password}
                  onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                  className="pl-10 w-full px-4 py-2 bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-600 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 dark:text-slate-200 transition-colors"
                  placeholder="Minimum 6 characters"
                />
              </div>
            </div>

            <div className="pt-4">
              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full flex justify-center items-center gap-2 py-2.5 px-4 border border-transparent rounded-xl shadow-sm text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              >
                {isSubmitting ? 'Creating Account...' : 'Create Account'}
              </button>
            </div>
          </form>
        </div>
      </div>
      <div className="bg-white dark:bg-slate-800/50 rounded-2xl border border-slate-200 dark:border-slate-700/50 overflow-hidden shadow-sm">
        <div className="p-6 border-b border-slate-200 dark:border-slate-700/50 flex items-center gap-3">
          <div className="p-2 bg-indigo-50 dark:bg-indigo-500/10 rounded-lg">
            <Users className="w-5 h-5 text-indigo-600 dark:text-indigo-400" />
          </div>
          <div>
            <h2 className="text-lg font-semibold text-slate-800 dark:text-slate-100">Affiliated Secretaries</h2>
            <p className="text-sm text-slate-500 dark:text-slate-400">List of active secretaries across your clinics.</p>
          </div>
        </div>
        <div className="p-0">
          {isLoadingSecretaries ? (
            <div className="p-6 text-center text-slate-500">Loading secretaries...</div>
          ) : secretaries.length === 0 ? (
            <div className="p-6 text-center text-slate-500">No secretaries found.</div>
          ) : (
            <div className="divide-y divide-slate-200 dark:divide-slate-700/50">
              {secretaries.map((sec) => (
                <div key={sec.id} className="p-6 flex items-center justify-between hover:bg-slate-50 dark:hover:bg-slate-800/80 transition-colors">
                  <div className="flex items-center gap-4">
                    <div className="h-10 w-10 rounded-full bg-indigo-100 dark:bg-indigo-900/40 flex items-center justify-center">
                      <span className="text-indigo-600 dark:text-indigo-400 font-bold">
                        {sec.f_name ? sec.f_name[0] : sec.name?.[0] || 'S'}
                      </span>
                    </div>
                    <div>
                      <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">{sec.f_name ? `${sec.f_name} ${sec.m_name ? sec.m_name + ' ' : ''}${sec.l_name}` : sec.name}</h3>
                      <p className="text-xs text-slate-500 dark:text-slate-400">{sec.email}</p>
                    </div>
                  </div>
                  <div className="text-right">
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-800 dark:bg-slate-700 dark:text-slate-200">
                      {sec.clinic || 'General Clinic'}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
