import React, { useState } from 'react';
import { Outlet, NavLink, useNavigate, useParams, useLocation } from 'react-router-dom';
import {
  ArrowLeft,
  User,
  FileText,
  Activity,
  FlaskConical,
  CalendarCheck,
  Stethoscope,
  ChevronRight,
  Moon,
  Sun,
  ClipboardList
} from 'lucide-react';
import Modal from '../components/ui/Modal';
import RequestState from '../components/ui/RequestState';
import WorkspacePatientHeader from '../components/workspace/WorkspacePatientHeader';
import Breadcrumbs from '../components/ui/Breadcrumbs';
import { FrontendAPI } from '../services/api';
import { formatClinicalAge, formatDateOfBirth } from '../utils/clinicalFormatters';
import { useAuth } from '../context/AuthContext';
import useDraftNavigation from '../hooks/useDraftNavigation';
import useClinicalDraft from '../hooks/useClinicalDraft';
import { useToast } from '../components/ui/ToastProvider';

export default function WorkspaceLayout() {
  const { patientId } = useParams();
  const { currentUser } = useAuth();
  const location = useLocation();
  const appointmentId = new URLSearchParams(location.search).get('appointmentId');
  // A patient/account switch must not reuse the previous encounter's state.
  return <PatientWorkspace key={`${currentUser?.uid}:${patientId}:${appointmentId || 'unscheduled'}`} />;
}

function PatientWorkspace() {
  const location = useLocation();
  const requestedAppointment = new URLSearchParams(location.search).get('appointmentId');
  const navigate = useNavigate();
  const { patientId } = useParams();
  const { currentUser } = useAuth();
  const { addToast } = useToast();
  const [patient, setPatient] = React.useState(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = useState(null);
  const [navigationError, setNavigationError] = useState(null);
  const [retry, setRetry] = useState(0);

  // Dark mode state
  const [isDarkMode, setIsDarkMode] = useState(() => {
    if (typeof window !== 'undefined') {
      return localStorage.getItem('theme') === 'dark' || (!localStorage.getItem('theme') && window.matchMedia('(prefers-color-scheme: dark)').matches);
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

  React.useEffect(() => { document.documentElement.classList.toggle('dark', isDarkMode); }, [isDarkMode]);

  const [formData, setFormData] = React.useState({
    appointmentId: requestedAppointment || undefined,
    subjective: '',
    objective: '',
    assessment: '',
    plan: ''
  });

  const [aiData, setAiData] = React.useState(null);
  const draft = useClinicalDraft(patientId, currentUser?.uid, formData, setFormData);

  const blocker = useDraftNavigation(patientId, draft.dirty, draft.saving);
  const ordersMeds = formData.ordersMeds || [];
  const ordersLabs = formData.ordersLabs || [];
  const setOrdersMeds = value => setFormData(previous => ({ ...previous, ordersMeds: typeof value === 'function' ? value(previous.ordersMeds || []) : value }));
  const setOrdersLabs = value => setFormData(previous => ({ ...previous, ordersLabs: typeof value === 'function' ? value(previous.ordersLabs || []) : value }));

  React.useEffect(() => {
    let isMounted = true;
    FrontendAPI.getPatient(patientId)
      .then(res => {
        if (isMounted) {
          setPatient({
            ...res,
            vitals: res.vitals || {},
            allergies: res.allergies ?? null
          });
          setLoading(false);
        }
      })
      .catch(error => {
        if (isMounted) { setError(error); setLoading(false); }
      });
    return () => { isMounted = false };
  }, [patientId, retry]);

  if (loading) {
    return (
      <div className="flex justify-center items-center h-screen bg-[#F8FAFC] dark:bg-slate-900 text-slate-800 dark:text-slate-100">
        <div className="text-primary font-bold animate-pulse text-lg">Loading Patient Record...</div>
      </div>
    );
  }

  if (error) return <RequestState error={error} onRetry={() => { setError(null); setLoading(true); setRetry(value => value + 1); }} />;

  if (!patient) {
    return (
      <div className="flex flex-col justify-center items-center h-screen bg-[#F8FAFC] dark:bg-slate-900">
        <h2 className="text-2xl font-bold text-slate-800 dark:text-slate-200">Patient Not Found</h2>
        <button onClick={() => navigate('/dashboard/patients')} className="mt-4 text-primary font-bold">Return to Directory</button>
      </div>
    );
  }

  const steps = [
    { path: `/workspace/${patient.id}/overview`, label: 'Overview', icon: User },
    { path: `/workspace/${patient.id}/consultation`, label: 'Clinical Notes (S&O)', icon: FileText },
    { path: `/workspace/${patient.id}/diagnostic-engine`, label: 'AI support (optional)', icon: Activity },
    { path: `/workspace/${patient.id}/assessment`, label: 'Assessment & Plan', icon: ClipboardList },
    { path: `/workspace/${patient.id}/orders`, label: 'Orders & Labs', icon: FlaskConical },
    { path: `/workspace/${patient.id}/follow-up`, label: 'Follow-up', icon: CalendarCheck },
  ];

  return (
    <div className="flex h-dvh bg-[#F8FAFC] dark:bg-slate-900 text-slate-800 dark:text-slate-100">
      <Modal isOpen={blocker.state === 'blocked'} onClose={() => blocker.reset?.()} title="Unsaved encounter changes" width="max-w-lg">
        <div className="p-6 space-y-4">
          <p>Your latest changes have not been saved. Save them before leaving or choose to leave without saving.</p>
          {navigationError && <p role="alert">{navigationError}</p>}
          <div className="flex flex-wrap gap-3">
            <button type="button" onClick={() => blocker.reset()} className="px-3 py-2 border rounded-lg">Stay</button>
            <button type="button" disabled={!draft.ready || !!draft.recoverableDraft || !!draft.conflict || !!draft.saving}
              onClick={async () => { try { setNavigationError(null); const saved = await draft.saveDraft(); if (saved.isCurrent === false) throw new Error('New edits arrived during saving. Save again before leaving.'); blocker.proceed(); } catch (error) { setNavigationError(error.message); } }} className="px-3 py-2 rounded-lg bg-blue-700 text-white disabled:opacity-50">Save and leave</button>
            <button type="button" disabled={!!draft.saving} onClick={() => blocker.proceed()} className="px-3 py-2 border rounded-lg disabled:opacity-50">Leave without saving</button>
          </div>
        </div>
      </Modal>
      {/* Workflow Sidebar */}
      <aside className="hidden lg:flex w-72 bg-white dark:bg-slate-800 border-r border-slate-200 dark:border-slate-700/60 flex flex-col shadow-sm z-10 shrink-0">
        <div className="p-4 border-b border-slate-100 dark:border-slate-700 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              onClick={() => navigate('/dashboard')}
              className="p-2 text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:text-slate-100 hover:bg-slate-100 dark:text-slate-400 dark:hover:text-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors"
              aria-label="Back to dashboard" title="Back to Dashboard"
            >
              <ArrowLeft size={20} />
            </button>
            <div>
              <h2 className="font-bold text-slate-800 dark:text-slate-200 text-lg flex items-center gap-2">
                <Stethoscope className="text-primary" size={20} />
                Consultation
              </h2>
            </div>
          </div>
          <button
            onClick={toggleDarkMode}
            className="p-2 text-slate-400 hover:text-slate-600 dark:text-slate-300 dark:hover:text-slate-200 transition-colors rounded-full hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700"
            aria-label="Toggle theme" title="Toggle theme"
          >
            {isDarkMode ? <Sun size={20} /> : <Moon size={20} />}
          </button>
        </div>

        {/* Patient Context Card */}
        <div className="p-5 border-b border-slate-100 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/40">
          <div className="flex items-start justify-between mb-3">
            <div>
              <h3 className="text-xl font-bold text-slate-900 dark:text-slate-100">{patient.name}</h3>
              <p className="text-sm text-slate-500 dark:text-slate-400">
                {patient.gender ? `${patient.gender} • ` : ''}{formatClinicalAge(patient)}
                {patient.dob && (
                  <span className="text-xs text-slate-400 dark:text-slate-500 block mt-0.5">
                    DOB: {formatDateOfBirth(patient.dob)}
                  </span>
                )}
              </p>
            </div>
            <div className="w-10 h-10 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold text-lg">
              {patient.name.split(' ').map(n => n[0]).join('')}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-y-2 mt-4 text-sm">
            <div>
              <span className="text-slate-500 dark:text-slate-400 text-xs block uppercase tracking-wider font-semibold">Blood</span>
              <span className="font-medium text-danger">{patient.bloodType}</span>
            </div>
            <div>
              <span className="text-slate-500 dark:text-slate-400 text-xs block uppercase tracking-wider font-semibold">Allergies</span>
              <span className="font-medium text-orange-600 truncate block" title={formData.allergies || patient.allergies?.join(', ') || (patient.allergyStatus === 'none-known' ? 'No known allergies (recorded)' : 'Not recorded')}>
                {formData.allergies || patient.allergies?.join(', ') || (patient.allergyStatus === 'none-known' ? 'No known allergies (recorded)' : 'Not recorded')}
              </span>
            </div>
            <div>
              <span className="text-slate-500 dark:text-slate-400 text-xs block uppercase tracking-wider font-semibold">Recorded BP (mmHg)</span>
              <span className="font-medium text-slate-700 dark:text-slate-300">{formData.bp || patient.vitals?.bp || 'N/A'}</span>
            </div>
            <div>
              <span className="text-slate-500 dark:text-slate-400 text-xs block uppercase tracking-wider font-semibold">Weight (kg)</span>
              <span className="font-medium text-slate-700 dark:text-slate-300">{formData.weight || patient.vitals?.weight || 'N/A'}</span>
            </div>
            <div>
              <span className="text-slate-500 dark:text-slate-400 text-xs block uppercase tracking-wider font-semibold">Height (cm)</span>
              <span className="font-medium text-slate-700 dark:text-slate-300">{formData.height || patient.vitals?.height || 'N/A'}</span>
            </div>
          </div>
        </div>

        {/* Navigation Stepper */}
        <div className="flex-1 overflow-y-auto p-4">
          <p className="text-xs font-bold text-slate-400 dark:text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-4 px-2">Workflow Steps</p>
          <nav className="space-y-1 relative">
            <div className="absolute left-[21px] top-6 bottom-6 w-0.5 bg-slate-100 dark:bg-slate-700 -z-10"></div>
            {steps.map((step) => (
              <NavLink
                key={step.path}
                to={step.path + location.search}
                className={({ isActive }) => `
                  group flex items-center gap-3 px-3 py-3 rounded-xl transition-all duration-200
                  ${isActive
                    ? 'bg-primary/5 text-primary shadow-sm ring-1 ring-primary/20'
                    : 'text-slate-500 dark:text-slate-400 hover:bg-slate-50 dark:bg-slate-800/50 dark:hover:bg-slate-700/60 hover:text-slate-800 dark:text-slate-100 dark:hover:text-slate-200'}
                `}
              >
                {({ isActive }) => (
                  <>
                    <div className={`
                      flex items-center justify-center w-8 h-8 rounded-full shrink-0
                      ${isActive ? 'bg-primary text-white shadow-md' : 'bg-white dark:bg-slate-800 border-2 border-slate-200 dark:border-slate-700 text-slate-400 dark:text-slate-500 dark:text-slate-400 group-hover:border-slate-300 dark:group-hover:border-slate-650'}
                    `}>
                      <step.icon size={16} />
                    </div>
                    <span className="font-medium flex-1">{step.label}</span>
                    {isActive && <ChevronRight size={18} className="text-primary/50" />}
                  </>
                )}
              </NavLink>
            ))}
          </nav>
        </div>
      </aside>

      {/* Main Workspace Area */}
      <main className="flex-1 min-w-0 overflow-y-auto relative bg-[#F8FAFC] dark:bg-slate-900">
        <div className="absolute inset-0 bg-gradient-to-b from-white/60 dark:from-slate-800/10 to-transparent h-64 pointer-events-none"></div>
        <div className="sticky top-0 z-20 bg-white dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 p-3 space-y-2">
          <WorkspacePatientHeader patient={patient} formData={formData} onReturn={() => navigate('/dashboard')} />
          <label className="lg:hidden block text-sm">Workspace step
            <select value={location.pathname} onChange={event => navigate(event.target.value + location.search)} className="block w-full mt-1 p-2 rounded-lg border bg-white dark:bg-slate-800">
              {steps.map(step => <option key={step.path} value={step.path}>{step.label}</option>)}
            </select>
          </label>
        </div>
        <div className="relative z-10 p-4 sm:p-6 lg:p-8 min-h-full">
          <Breadcrumbs />
          <p role="status" className="text-sm text-slate-600 dark:text-slate-300 mb-3">{draft.status || 'Loading private draft...'}</p>
          {(!draft.ready || draft.conflict) && <button type="button" onClick={() => draft.reloadDraft().catch(error => addToast(error.message, 'error'))} className="mb-3 px-3 py-2 rounded-lg border">Reload server draft for review (keeps your current text until you choose Restore)</button>}
          {draft.recoverableDraft && (
            <div className="flex items-center gap-3 mb-4 p-3 rounded-lg bg-amber-50 text-slate-800">
              <span>A private draft ({draft.recoverableDraft.formData?.appointmentId ? 'scheduled encounter' : 'unscheduled encounter'}) is available from {new Date(draft.recoverableDraft.savedAt).toLocaleString('en-PH', { timeZone: 'Asia/Manila' }) + ' (Asia/Manila)'}.</span>
              <button onClick={draft.restoreDraft} className="font-semibold underline">Restore</button>
              <button onClick={() => draft.discardDraft().catch(error => addToast(error.message, 'error'))} className="font-semibold underline">Discard</button>
            </div>
          )}
          <Outlet context={{ patient, formData, setFormData, aiData, setAiData, ordersMeds, setOrdersMeds, ordersLabs, setOrdersLabs, draft }} />
        </div>
      </main>
    </div>
  );
}
