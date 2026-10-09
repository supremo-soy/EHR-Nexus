import { Suspense, lazy } from 'react';
import { createBrowserRouter, createRoutesFromElements, RouterProvider, Outlet, Route, Navigate } from 'react-router-dom';
import DashboardLayout from './layouts/DashboardLayout';
import WorkspaceLayout from './layouts/WorkspaceLayout';
import Login from './pages/Login';

// Main Doctor Dashboard Pages (Lazy Loaded)
const DoctorDashboard = lazy(() => import('./pages/DoctorDashboard'));
const PatientRecord = lazy(() => import('./pages/PatientRecord'));
const Consultation = lazy(() => import('./pages/Consultation'));
const Laboratory = lazy(() => import('./pages/Laboratory'));
const Appointments = lazy(() => import('./pages/Appointments'));
const Orders = lazy(() => import('./pages/Orders'));
const FeedbackReview = lazy(() => import('./pages/doctor/FeedbackReview'));
const StaffManagement = lazy(() => import('./pages/doctor/StaffManagement'));

// Workspace Pages (Lazy Loaded)
const WorkspaceOverview = lazy(() => import('./pages/workspace/WorkspaceOverview'));
const WorkspaceConsultation = lazy(() => import('./pages/workspace/WorkspaceConsultation'));
const DiagnosticEngine = lazy(() => import('./pages/workspace/DiagnosticEngine'));
const WorkspaceAssessment = lazy(() => import('./pages/workspace/WorkspaceAssessment'));
const WorkspaceOrders = lazy(() => import('./pages/workspace/WorkspaceOrders'));
const WorkspaceFollowUp = lazy(() => import('./pages/workspace/WorkspaceFollowUp'));

// Patient Module (Lazy Loaded)
import PatientLayout from './layouts/PatientLayout';
const PatientDashboard = lazy(() => import('./pages/patient/PatientDashboard'));
const PatientAppointments = lazy(() => import('./pages/patient/PatientAppointments'));
const PatientRecords = lazy(() => import('./pages/patient/PatientRecords'));
const PatientDiagnosis = lazy(() => import('./pages/patient/PatientDiagnosis'));
const PatientOrders = lazy(() => import('./pages/patient/PatientOrders'));
const PatientHistory = lazy(() => import('./pages/patient/PatientHistory'));
const PatientMedications = lazy(() => import('./pages/patient/PatientMedications'));

// Secretary Module (Lazy Loaded)
import SecretaryLayout from './layouts/SecretaryLayout';
const SecretaryDashboard = lazy(() => import('./pages/secretary/SecretaryDashboard'));
const SecretaryAppointments = lazy(() => import('./pages/secretary/SecretaryAppointments'));
const SecretaryRequests = lazy(() => import('./pages/secretary/SecretaryRequests'));
const SecretaryPatients = lazy(() => import('./pages/secretary/SecretaryPatients'));

// Admin Module (Lazy Loaded)
import AdminLayout from './layouts/AdminLayout';
const AdminDashboard = lazy(() => import('./pages/admin/AdminDashboard'));
const UserManagement = lazy(() => import('./pages/admin/UserManagement'));
const AuditLogs = lazy(() => import('./pages/admin/AuditLogs'));

import { ToastProvider } from './components/ui/ToastProvider';
import { AuthProvider } from './context/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';
import ResourceBoundary from './components/ui/ResourceBoundary';

const PageLoader = () => (
  <div className="flex h-screen w-full items-center justify-center bg-slate-50 dark:bg-slate-900">
    <div className="flex flex-col items-center gap-3">
      <div className="h-10 w-10 animate-spin rounded-full border-4 border-primary border-t-transparent" />
      <span className="text-sm font-medium text-slate-500 dark:text-slate-400">Loading module...</span>
    </div>
  </div>
);

const router = createBrowserRouter(createRoutesFromElements(
  <Route element={<Suspense fallback={<PageLoader />}><Outlet /></Suspense>}>
            {/* Public Routes */}
            <Route path="/" element={<Login />} />

            {/* Main Dashboard Layout */}
          <Route path="/dashboard" element={
            <ProtectedRoute allowedRoles={['Doctor', 'Healthcare Worker', 'Administrator']}>
              <DashboardLayout />
            </ProtectedRoute>
          }>
            <Route index element={<ResourceBoundary key="DoctorDashboard" operations={['getDashboardData']}><DoctorDashboard /></ResourceBoundary>} />
            <Route path="patients" element={<ResourceBoundary key="PatientRecord" operations={['getPatients']}><PatientRecord /></ResourceBoundary>} />
            <Route path="consultations" element={<ResourceBoundary key="Consultation" operations={['getDoctorConsultations', 'getAppointments', 'getPatients']}><Consultation /></ResourceBoundary>} />
            <Route path="orders" element={<ResourceBoundary key="Orders" operations={['getOrders', 'getPatients']}><Orders /></ResourceBoundary>} />
            <Route path="laboratories" element={<ResourceBoundary key="Laboratory" operations={['getLaboratoryResults', 'getPatients']}><Laboratory /></ResourceBoundary>} />
            <Route path="appointments" element={<ResourceBoundary key="Appointments" operations={['getAppointments', 'getDoctors', 'getPatients']}><Appointments /></ResourceBoundary>} />
            <Route path="feedback" element={<ProtectedRoute allowedRoles={['Doctor', 'Administrator']}><ResourceBoundary key="FeedbackReview" operations={['getAIFeedback']}><FeedbackReview /></ResourceBoundary></ProtectedRoute>} />
            <Route path="staff" element={<ResourceBoundary key="StaffManagement" operations={['getSecretaries']}><StaffManagement /></ResourceBoundary>} />
          </Route>

          {/* Patient Workspace Layout */}
          <Route path="/workspace/:patientId" element={
            <ProtectedRoute allowedRoles={['Doctor', 'Healthcare Worker', 'Administrator']}>
              <WorkspaceLayout />
            </ProtectedRoute>
          }>
            <Route index element={<Navigate to="overview" replace />} />
            <Route path="overview" element={<WorkspaceOverview />} />
            <Route path="consultation" element={<WorkspaceConsultation />} />
            <Route path="diagnostic-engine" element={<DiagnosticEngine />} />
            <Route path="assessment" element={<WorkspaceAssessment />} />
            <Route path="orders" element={<WorkspaceOrders />} />
            <Route path="follow-up" element={<WorkspaceFollowUp />} />
          </Route>

          {/* Patient Portal */}
          <Route path="/patient" element={
            <ProtectedRoute allowedRoles={['Patient']}>
              <PatientLayout />
            </ProtectedRoute>
          }>
            <Route index element={<ResourceBoundary key="PatientDashboard" operations={['getAppointments', 'getOrders', 'getConsultations']}><PatientDashboard /></ResourceBoundary>} />
            <Route path="appointments" element={<ResourceBoundary key="PatientAppointments" operations={['getAppointments', 'getDoctors']}><PatientAppointments /></ResourceBoundary>} />
            <Route path="records" element={<ResourceBoundary key="PatientRecords" operations={['getRequests']}><PatientRecords /></ResourceBoundary>} />
            <Route path="diagnosis" element={<ResourceBoundary key="PatientDiagnosis" operations={['getConsultations']}><PatientDiagnosis /></ResourceBoundary>} />
            <Route path="medications" element={<ResourceBoundary key="PatientMedications" operations={['getMedications']}><PatientMedications /></ResourceBoundary>} />
            <Route path="orders" element={<ResourceBoundary key="PatientOrders" operations={['getOrders', 'getConsultations']}><PatientOrders /></ResourceBoundary>} />
            <Route path="history" element={<ResourceBoundary key="PatientHistory" operations={['getConsultations']}><PatientHistory /></ResourceBoundary>} />
          </Route>

          {/* Secretary Portal */}
          <Route path="/secretary" element={
            <ProtectedRoute allowedRoles={['Secretary']}>
              <SecretaryLayout />
            </ProtectedRoute>
          }>
            <Route index element={<ResourceBoundary key="SecretaryDashboard" operations={['getPatients', 'getRequests', 'getAppointments']}><SecretaryDashboard /></ResourceBoundary>} />
            <Route path="appointments" element={<ResourceBoundary key="SecretaryAppointments" operations={['getAppointments']}><SecretaryAppointments /></ResourceBoundary>} />
            <Route path="requests" element={<ResourceBoundary key="SecretaryRequests" operations={['getRequests']}><SecretaryRequests /></ResourceBoundary>} />
            <Route path="patients" element={<ResourceBoundary key="SecretaryPatients" operations={['getPatients']}><SecretaryPatients /></ResourceBoundary>} />
          </Route>

          {/* System Admin Portal */}
          <Route path="/admin" element={
            <ProtectedRoute allowedRoles={['Administrator']}>
              <AdminLayout />
            </ProtectedRoute>
          }>
            <Route index element={<ResourceBoundary key="AdminDashboard" operations={['adminGetUsers']}><AdminDashboard /></ResourceBoundary>} />
            <Route path="users" element={<ResourceBoundary key="UserManagement" operations={['adminGetUsers']}><UserManagement /></ResourceBoundary>} />
            <Route path="feedback" element={<ResourceBoundary key="FeedbackReview" operations={['getAIFeedback']}><FeedbackReview /></ResourceBoundary>} />
            <Route path="audit-logs" element={<ResourceBoundary key="AuditLogs" operations={['adminGetAuditLogs']}><AuditLogs /></ResourceBoundary>} />
            <Route path="settings" element={<Navigate to="/admin" replace />} />
          </Route>
  </Route>
));

function App() {
  return <AuthProvider><ToastProvider><RouterProvider router={router} /></ToastProvider></AuthProvider>;
}
export default App;
