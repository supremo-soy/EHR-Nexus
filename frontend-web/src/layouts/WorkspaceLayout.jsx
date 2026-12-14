import React, { useCallback, useState } from 'react';
import { Outlet, useNavigate, useParams, useLocation } from 'react-router-dom';
import {
  ArrowLeft,
  User,
  FileText,
  Activity,
  FlaskConical,
  CalendarCheck,
  Stethoscope,
  ClipboardList
} from 'lucide-react';
import Modal from '../components/ui/Modal';
import RequestState from '../components/ui/RequestState';
import WorkspacePatientHeader from '../components/workspace/WorkspacePatientHeader';
import Breadcrumbs from '../components/ui/Breadcrumbs';
import { FrontendAPI } from '../services/api';
import WorkspacePatientCard from '../components/workspace/WorkspacePatientCard';
import WorkspaceNavigation from '../components/workspace/WorkspaceNavigation';
import { updateWorkspaceDraft } from '../utils/workspaceFlow';
import { useAuth } from '../context/AuthContext';
import useDraftNavigation from '../hooks/useDraftNavigation';
import useClinicalDraft from '../hooks/useClinicalDraft';
import { useToast } from '../components/ui/ToastProvider';
import { inAndroidApp } from '../utils/appShell';

const restoreWorkspaceContent = content => ({ ...content, diagnosticInputVersion: content.diagnosticInputVersion || crypto.randomUUID() });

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


  const [formData, setRawFormData] = React.useState(() => ({
    diagnosticInputVersion: crypto.randomUUID(),
    appointmentId: requestedAppointment || undefined,
    subjective: '',
    objective: '',
    assessment: '',
    plan: ''
  }));
  const setFormData = useCallback(value => setRawFormData(previous => updateWorkspaceDraft(previous, value)), []);

  const [aiData, setAiData] = React.useState(null);
  const draft = useClinicalDraft(patientId, currentUser?.uid, formData, setRawFormData, restoreWorkspaceContent);

  const blocker = useDraftNavigation(patientId, draft.dirty, draft.saving, draft.hasUnsavedChanges, draft.hasPendingWrites);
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
    { path: `/workspace/${patient.id}/diagnostic-engine`, label: 'AI support', icon: Activity },
    { path: `/workspace/${patient.id}/assessment`, label: 'Assessment & Plan', icon: ClipboardList },
    { path: `/workspace/${patient.id}/orders`, label: 'Rx prescriptions & labs', icon: FlaskConical },
    { path: `/workspace/${patient.id}/summary`, label: 'Summary', icon: FileText },
    { path: `/workspace/${patient.id}/follow-up`, label: 'Follow-up', icon: CalendarCheck },
  ].filter((step, index) => index === 0 || !inAndroidApp()); // the app shows the record overview only
  const savedAppointment = draft.recoverableDraft?.formData?.appointmentId || draft.recoverableDraft?.formData?.completionCommand?.appointmentId || '';
  const differentDraftEncounter = Boolean(draft.recoverableDraft && savedAppointment !== (requestedAppointment || ''));

  return (
    <div className="portal-frame consultation-workspace flex h-dvh bg-[#F8FAFC] dark:bg-slate-900 text-slate-800 dark:text-slate-100">
      <Modal isOpen={blocker.state === 'blocked'} onClose={() => blocker.reset?.()} title="Unsaved encounter changes" width="max-w-lg">
        <div className="p-6 space-y-4">
          <p>Your latest changes have not been saved. Save them before leaving or choose to leave without saving.</p>
          {navigationError && <p role="alert">{navigationError}</p>}
          <div className="flex flex-wrap gap-3">
            <button type="button" onClick={() => blocker.reset()} className="px-3 py-2 border rounded-lg">Stay</button>
            <button type="button" disabled={!draft.ready || !!draft.recoverableDraft || !!draft.conflict || !!draft.saving}
              onClick={async () => { try { setNavigationError(null); const saved = await draft.saveDraft(); if (saved.isCurrent === false) throw new Error('New edits arrived while saving. Save again before leaving.'); blocker.proceed(); } catch (error) { setNavigationError(error.message); } }} className="px-3 py-2 rounded-lg bg-blue-700 text-white disabled:opacity-50">Save and leave</button>
            <button type="button" disabled={!!draft.saving} onClick={() => blocker.proceed()} className="px-3 py-2 border rounded-lg disabled:opacity-50">Leave without saving</button>
          </div>
        </div>
      </Modal>
      {/* Workflow Sidebar */}
      <aside className="portal-sidebar hidden lg:flex w-72 bg-white dark:bg-slate-800 border-r border-slate-200 dark:border-slate-700/60 flex flex-col overflow-y-auto z-10 shrink-0">
        <div className="p-4 border-b border-slate-100 dark:border-slate-700 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              onClick={() => navigate('/dashboard')}
              className="p-2 text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:text-slate-100 hover:bg-slate-100 dark:hover:text-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors"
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
        </div>

        <WorkspacePatientCard patient={patient} formData={formData}/>
        <WorkspaceNavigation steps={steps} search={location.search} formData={formData} aiData={aiData}/>
      </aside>

      {/* Main Workspace Area */}
      <main id="main-content" tabIndex={-1} className="flex-1 min-w-0 overflow-y-auto relative bg-[#F8FAFC] dark:bg-slate-900">
        <div className="absolute inset-0 bg-linear-to-b from-white/60 dark:from-slate-800/10 to-transparent h-64 pointer-events-none"></div>
        <div className="relative lg:sticky top-0 z-20 bg-white dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 p-3 space-y-2">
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
            <div className="flex flex-wrap items-center gap-3 mb-4 p-4 rounded-xl border border-slate-200 bg-slate-50 text-sm text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200">
              <span>A private draft ({draft.recoverableDraft.formData?.appointmentId ? 'scheduled encounter' : 'unscheduled encounter'}) is available from {new Date(draft.recoverableDraft.savedAt).toLocaleString('en-PH', { timeZone: 'Asia/Manila' }) + ' (Asia/Manila)'}.</span>
              {differentDraftEncounter ? <><span>This draft belongs to another encounter. Open that encounter to restore it.</span><button type="button" onClick={() => navigate(`/workspace/${patient.id}/overview${savedAppointment ? `?appointmentId=${encodeURIComponent(savedAppointment)}` : ''}`)} className="font-semibold underline">Open saved encounter</button></> : <button type="button" onClick={draft.restoreDraft} className="font-semibold underline">Restore</button>}
              <button onClick={() => draft.discardDraft().catch(error => addToast(error.message, 'error'))} className="font-semibold underline">Discard</button>
            </div>
          )}
          {formData.completionCommand && !/\/(summary|follow-up)$/.test(location.pathname) && <div role="status" className="mb-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-900 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-200"><p className="font-semibold">A signing request is awaiting confirmation.</p><p className="mt-1">These inputs are locked until the saved request is resolved.</p><button type="button" onClick={() => navigate(`/workspace/${patient.id}/follow-up${location.search}`)} className="mt-3 rounded-lg bg-blue-600 px-4 py-2 font-semibold text-white">Resolve signing status</button></div>}
          <div className="consultation-step" inert={Boolean(formData.completionCommand && !/\/(summary|follow-up)$/.test(location.pathname)) || undefined}>
            <Outlet context={{ patient, formData, setFormData, aiData, setAiData, ordersMeds, setOrdersMeds, ordersLabs, setOrdersLabs, draft }} />
          </div>
        </div>
      </main>
    </div>
  );
}
