import React, { Suspense, lazy } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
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

const PageLoader = () => (
  <div className="flex h-screen w-full items-center justify-center bg-slate-50 dark:bg-slate-900">
    <div className="flex flex-col items-center gap-3">
      <div className="h-10 w-10 animate-spin rounded-full border-4 border-primary border-t-transparent" />
      <span className="text-sm font-medium text-slate-500 dark:text-slate-400">Loading module...</span>
    </div>
  </div>
);

function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <Router>
          <Suspense fallback={<PageLoader />}>
            <Routes>
            {/* Public Routes */}
            <Route path="/" element={<Login />} />

            {/* Main Dashboard Layout */}
          <Route path="/dashboard" element={
            <ProtectedRoute allowedRoles={['Doctor', 'Healthcare Worker', 'Administrator']}>
              <DashboardLayout />
            </ProtectedRoute>
          }>
            <Route index element={<DoctorDashboard />} />
            <Route path="patients" element={<PatientRecord />} />
            <Route path="consultations" element={<Consultation />} />
            <Route path="orders" element={<Orders />} />
            <Route path="laboratories" element={<Laboratory />} />
            <Route path="appointments" element={<Appointments />} />
            <Route path="staff" element={<StaffManagement />} />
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
            <Route path="appointments" element={<SecretaryAppointments />} />
            <Route path="requests" element={<SecretaryRequests />} />
            <Route path="patients" element={<SecretaryPatients />} />
          </Route>

          {/* System Admin Portal */}
          <Route path="/admin" element={
            <ProtectedRoute allowedRoles={['Administrator']}>
              <AdminLayout />
            </ProtectedRoute>
          }>
            <Route index element={<AdminDashboard />} />
            <Route path="users" element={<UserManagement />} />
            <Route path="audit-logs" element={<AuditLogs />} />
            <Route path="settings" element={<div className="p-8 text-slate-500">System Settings Module Coming Soon</div>} />
          </Route>
        </Routes>
      </Suspense>
      </Router>
    </ToastProvider>
    </AuthProvider>
  );
}

export default App;
