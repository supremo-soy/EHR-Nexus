import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import DashboardLayout from './layouts/DashboardLayout';
import WorkspaceLayout from './layouts/WorkspaceLayout';
import Login from './pages/Login';
import DoctorDashboard from './pages/DoctorDashboard';
import PatientRecord from './pages/PatientRecord';
import Consultation from './pages/Consultation';
import Laboratory from './pages/Laboratory';
import Appointments from './pages/Appointments';
import Orders from './pages/Orders';
import StaffManagement from './pages/doctor/StaffManagement';
// Workspace Pages
import WorkspaceOverview from './pages/workspace/WorkspaceOverview';
import WorkspaceConsultation from './pages/workspace/WorkspaceConsultation';
import DiagnosticEngine from './pages/workspace/DiagnosticEngine';
import WorkspaceAssessment from './pages/workspace/WorkspaceAssessment';
import WorkspaceOrders from './pages/workspace/WorkspaceOrders';
import WorkspaceFollowUp from './pages/workspace/WorkspaceFollowUp';

// Patient Module
import PatientLayout from './layouts/PatientLayout';
import PatientDashboard from './pages/patient/PatientDashboard';
import PatientAppointments from './pages/patient/PatientAppointments';
import PatientRecords from './pages/patient/PatientRecords';
import PatientDiagnosis from './pages/patient/PatientDiagnosis';
import PatientOrders from './pages/patient/PatientOrders';
import PatientHistory from './pages/patient/PatientHistory';
import PatientMedications from './pages/patient/PatientMedications';

// Secretary Module
import SecretaryLayout from './layouts/SecretaryLayout';
import SecretaryDashboard from './pages/secretary/SecretaryDashboard';
import SecretaryAppointments from './pages/secretary/SecretaryAppointments';
import SecretaryRequests from './pages/secretary/SecretaryRequests';
import SecretaryPatients from './pages/secretary/SecretaryPatients';

import AdminLayout from './layouts/AdminLayout';
import AdminDashboard from './pages/admin/AdminDashboard';
import UserManagement from './pages/admin/UserManagement';
import AuditLogs from './pages/admin/AuditLogs';

import { ToastProvider } from './components/ui/ToastProvider';
import { AuthProvider } from './context/AuthContext';
import ProtectedRoute from './components/ProtectedRoute';

function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <Router>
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
      </Router>
    </ToastProvider>
    </AuthProvider>
  );
}

export default App;
