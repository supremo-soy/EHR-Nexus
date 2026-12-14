import { Suspense, lazy, useEffect } from 'react';
import { ContentSkeleton } from './components/ui/AppSkeleton';
import { wasSignedIn } from './utils/viewCache';
import { createBrowserRouter, createRoutesFromElements, RouterProvider, Outlet, Route, Navigate } from 'react-router-dom';
const DashboardLayout = lazy(() => import('./layouts/DashboardLayout'));
const WorkspaceLayout = lazy(() => import('./layouts/WorkspaceLayout'));
import WorkspaceIndexRedirect from './components/workspace/WorkspaceIndexRedirect';
import Login from './pages/Login';
const SecretaryActivation = lazy(() => import('./pages/SecretaryActivation'));
const ClinicRegistration = lazy(() => import('./pages/ClinicRegistration'));

// Clinic administrator (Lazy Loaded)
const ClinicLayout = lazy(() => import('./layouts/ClinicLayout'));
const ClinicHome = lazy(() => import('./pages/clinic/ClinicHome'));
const ClinicStaff = lazy(() => import('./pages/clinic/ClinicStaff'));
const ClinicPatientAccounts = lazy(() => import('./pages/clinic/ClinicPatientAccounts'));
const ClinicSubscription = lazy(() => import('./pages/clinic/ClinicSubscription'));
const ClinicDetails = lazy(() => import('./pages/clinic/ClinicDetails'));

// Main Doctor Dashboard Pages (Lazy Loaded)
const DoctorDashboard = lazy(() => import('./pages/DoctorDashboard'));
const PatientRecord = lazy(() => import('./pages/PatientRecord'));
const Consultation = lazy(() => import('./pages/Consultation'));
const Laboratory = lazy(() => import('./pages/Laboratory'));
const Appointments = lazy(() => import('./pages/Appointments'));
const Orders = lazy(() => import('./pages/Orders'));
const FeedbackReview = lazy(() => import('./pages/doctor/FeedbackReview'));
const DocumentApprovals = lazy(() => import('./pages/doctor/DocumentApprovals'));
const StaffManagement = lazy(() => import('./pages/doctor/StaffManagement'));

// Workspace Pages (Lazy Loaded)
const WorkspaceOverview = lazy(() => import('./pages/workspace/WorkspaceOverview'));
const WorkspaceConsultation = lazy(() => import('./pages/workspace/WorkspaceConsultation'));
const DiagnosticEngine = lazy(() => import('./pages/workspace/DiagnosticEngine'));
const WorkspaceAssessment = lazy(() => import('./pages/workspace/WorkspaceAssessment'));
const WorkspaceOrders = lazy(() => import('./pages/workspace/WorkspaceOrders'));
const WorkspaceFollowUp = lazy(() => import('./pages/workspace/WorkspaceFollowUp'));
const WorkspaceSummary = lazy(() => import('./pages/workspace/WorkspaceSummary'));

// Patient Module (Lazy Loaded)
const PatientLayout = lazy(() => import('./layouts/PatientLayout'));
const PatientDashboard = lazy(() => import('./pages/patient/PatientDashboard'));
const PatientAppointments = lazy(() => import('./pages/patient/PatientAppointments'));
const PatientRecords = lazy(() => import('./pages/patient/PatientRecords'));
const PatientDiagnosis = lazy(() => import('./pages/patient/PatientDiagnosis'));
const PatientOrders = lazy(() => import('./pages/patient/PatientOrders'));
const PatientHistory = lazy(() => import('./pages/patient/PatientHistory'));
const PatientMedications = lazy(() => import('./pages/patient/PatientMedications'));

// Secretary Module (Lazy Loaded)
const SecretaryLayout = lazy(() => import('./layouts/SecretaryLayout'));
const SecretaryDashboard = lazy(() => import('./pages/secretary/SecretaryDashboard'));
const SecretaryAppointments = lazy(() => import('./pages/secretary/SecretaryAppointments'));
const SecretaryRequests = lazy(() => import('./pages/secretary/SecretaryRequests'));
const SecretaryPatients = lazy(() => import('./pages/secretary/SecretaryPatients'));
const SecretaryDocuments = lazy(() => import('./pages/secretary/SecretaryDocuments'));
const SecretaryPayments = lazy(() => import('./pages/secretary/SecretaryPayments'));
const SecretarySchedules = lazy(() => import('./pages/secretary/SecretarySchedules'));

// Admin Module (Lazy Loaded)
const AdminLayout = lazy(() => import('./layouts/AdminLayout'));
const AdminDashboard = lazy(() => import('./pages/admin/AdminDashboard'));
const Clinics = lazy(() => import('./pages/admin/Clinics'));
const ClinicDetail = lazy(() => import('./pages/admin/ClinicDetail'));
const UserManagement = lazy(() => import('./pages/admin/UserManagement'));
const AuditLogs = lazy(() => import('./pages/admin/AuditLogs'));

import { ToastProvider } from './components/ui/ToastProvider';
import ReauthenticationDialog from './components/ui/ReauthenticationDialog';
import { AuthProvider } from './context/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';
import ResourceBoundary from './components/ui/ResourceBoundary';
import RouteErrorBoundary from './components/ui/RouteErrorBoundary';
import RouteAccessibility from './components/ui/RouteAccessibility';
import AppLoader from './components/ui/AppLoader';
import ComputerOnly from './components/ui/ComputerOnly';
import { inAndroidApp } from './utils/appShell';

// Inside a portal the page area shows a page-shaped skeleton; elsewhere the branded loader.
// In the Android app, consultations, AI diagnosis, the lab report reader and document signing show a note to use a computer instead.
const doctorOnComputer = page => inAndroidApp() ? <ComputerOnly /> : page;
const PageLoader = () => wasSignedIn() ? <div className="p-4 sm:p-6"><ContentSkeleton /></div> : <AppLoader message="Loading page..." />;

const router = createBrowserRouter(createRoutesFromElements(
  <Route errorElement={<RouteErrorBoundary />} element={<><RouteAccessibility/><Suspense fallback={<PageLoader />}><Outlet /></Suspense></>}>
            {/* Public Routes */}
            <Route path="/" element={<Login />} />
            <Route path="/staff/activate" element={<SecretaryActivation />} />
            <Route path="/patient/activate" element={<SecretaryActivation accountKind="patient" />} />
            <Route path="/doctor/activate" element={<SecretaryActivation accountKind="doctor" />} />
            <Route path="/clinic/activate" element={<SecretaryActivation accountKind="clinic" />} />
            <Route path="/clinic/register" element={<ClinicRegistration />} />

            {/* Main Dashboard Layout */}
          <Route path="/dashboard" element={
            <ProtectedRoute allowedRoles={['Doctor', 'Administrator']}>
              <DashboardLayout />
            </ProtectedRoute>
          }>
            <Route index element={<ResourceBoundary key="DoctorDashboard" operations={['getDashboardData']}><DoctorDashboard /></ResourceBoundary>} />
            <Route path="patients" element={<PatientRecord />} />
            {/* The Android app is for checking; diagnosing and AI support are done on a computer. */}
            <Route path="consultations" element={doctorOnComputer(<Consultation />)} />
            <Route path="orders" element={<Orders />} />
            <Route path="laboratories" element={doctorOnComputer(<Laboratory />)} />
            <Route path="appointments" element={<Appointments />} />
            <Route path="availability" element={<SecretarySchedules own />} />
            <Route path="feedback" element={<ProtectedRoute allowedRoles={['Doctor']}>{doctorOnComputer(<FeedbackReview />)}</ProtectedRoute>} />
            <Route path="requests" element={<ProtectedRoute allowedRoles={['Doctor']}>{doctorOnComputer(<DocumentApprovals />)}</ProtectedRoute>} />
            <Route path="staff" element={<ResourceBoundary key="StaffManagement" operations={['getSecretaries']}><StaffManagement /></ResourceBoundary>} />
          </Route>

          {/* Patient Workspace Layout */}
          <Route path="/workspace/:patientId" element={
            <ProtectedRoute allowedRoles={['Doctor']}>
              <WorkspaceLayout />
            </ProtectedRoute>
          }>
            <Route index element={<WorkspaceIndexRedirect />} />
            <Route path="overview" element={<WorkspaceOverview />} errorElement={<RouteErrorBoundary />} />
            <Route path="consultation" element={doctorOnComputer(<WorkspaceConsultation />)} errorElement={<RouteErrorBoundary />} />
            <Route path="diagnostic-engine" element={doctorOnComputer(<DiagnosticEngine />)} errorElement={<RouteErrorBoundary />} />
            <Route path="assessment" element={doctorOnComputer(<WorkspaceAssessment />)} errorElement={<RouteErrorBoundary />} />
            <Route path="orders" element={doctorOnComputer(<WorkspaceOrders />)} errorElement={<RouteErrorBoundary />} />
            <Route path="summary" element={doctorOnComputer(<WorkspaceSummary />)} errorElement={<RouteErrorBoundary />} />
            <Route path="follow-up" element={doctorOnComputer(<WorkspaceFollowUp />)} errorElement={<RouteErrorBoundary />} />
          </Route>

          {/* Patient Portal */}
          <Route path="/patient" element={
            <ProtectedRoute allowedRoles={['Patient']}>
              <PatientLayout />
            </ProtectedRoute>
          }>
            <Route index element={<PatientDashboard />} />
            <Route path="appointments" element={<PatientAppointments />} />
            <Route path="records" element={<PatientRecords />} />
            <Route path="diagnosis" element={<PatientDiagnosis />} />
            <Route path="medications" element={<PatientMedications />} />
            <Route path="orders" element={<PatientOrders />} />
            <Route path="history" element={<PatientHistory />} />
          </Route>

          {/* Secretary Portal */}
          <Route path="/secretary" element={
            <ProtectedRoute allowedRoles={['Secretary']}>
              <SecretaryLayout />
            </ProtectedRoute>
          }>
            <Route index element={<SecretaryDashboard />} />
            <Route path="appointments" element={<ResourceBoundary key="SecretaryAppointments" operations={['getAppointments']}><SecretaryAppointments /></ResourceBoundary>} />
            <Route path="requests" element={<SecretaryRequests />} />
            <Route path="patients" element={<ResourceBoundary key="SecretaryPatients" operations={['getPatients']}><SecretaryPatients /></ResourceBoundary>} />
            <Route path="documents" element={<SecretaryDocuments />} />
            <Route path="payments" element={<SecretaryPayments />} />
            <Route path="schedules" element={<SecretarySchedules />} />
          </Route>

          {/* System Admin Portal */}
          <Route path="/admin" element={
            <ProtectedRoute allowedRoles={['Administrator']}>
              <AdminLayout />
            </ProtectedRoute>
          }>
            <Route index element={<AdminDashboard />} />
            <Route path="clinics" element={<Clinics />} />
            <Route path="clinics/:clinicId" element={<ClinicDetail />} />
            {/* Subscriptions are shown on each clinic's page; all payments are a tab of Clinics. */}
            <Route path="subscriptions" element={<Navigate to="/admin/clinics?tab=payments" replace />} />
            <Route path="users" element={<UserManagement />} />
            <Route path="audit-logs" element={<AuditLogs />} />
            <Route path="*" element={<Navigate to="/admin" replace />} />
          </Route>

          {/* Clinic Administrator Portal */}
          <Route path="/clinic" element={
            <ProtectedRoute allowedRoles={['ClinicAdmin']}>
              <ClinicLayout />
            </ProtectedRoute>
          }>
            <Route index element={<ClinicHome />} />
            <Route path="doctors" element={<ClinicStaff role="Doctor" />} />
            <Route path="secretaries" element={<ClinicStaff role="Secretary" />} />
            <Route path="patients" element={<ClinicPatientAccounts />} />
            <Route path="details" element={<ClinicDetails />} />
            <Route path="subscription" element={<ClinicSubscription />} />
            <Route path="*" element={<Navigate to="/clinic" replace />} />
          </Route>
  </Route>
));

function GlobalInputValidation() {
  useEffect(() => {
    const textTypes = new Set(['text', 'search', 'email', 'url', 'tel']);
    const prepare = control => {
      if (!(control instanceof HTMLInputElement || control instanceof HTMLTextAreaElement)) return;
      const type = control instanceof HTMLInputElement ? control.type : 'textarea';
      if (type === 'number') {
        const value = control.value.trim();
        control.setCustomValidity(value && !Number.isFinite(Number(value)) ? 'Enter a valid number.' : '');
      } else if (textTypes.has(type) || type === 'textarea') {
        if (!control.hasAttribute('maxlength')) control.maxLength = type === 'search' ? 200 : type === 'textarea' ? 20000 : 10000;
        if (type === 'email') {
          control.setCustomValidity('');
          if (control.value && !control.validity.valid) control.setCustomValidity('Enter a valid email address.');
        } else control.setCustomValidity('');
      }
    };
    const onInput = event => prepare(event.target);
    const onSubmit = event => {
      const form = event.target;
      [...form.elements].forEach(prepare);
      if (!form.checkValidity()) { event.preventDefault(); form.reportValidity(); }
    };
    document.addEventListener('input', onInput, true);
    document.addEventListener('submit', onSubmit, true);
    document.querySelectorAll('input,textarea').forEach(prepare);
    return () => { document.removeEventListener('input', onInput, true); document.removeEventListener('submit', onSubmit, true); };
  }, []);
  return null;
}

function App() {
  return <AuthProvider><ToastProvider><GlobalInputValidation /><ReauthenticationDialog /><RouterProvider router={router} /></ToastProvider></AuthProvider>;
}
export default App;
