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

// Workspace Pages
import WorkspaceOverview from './pages/workspace/WorkspaceOverview';
import WorkspaceConsultation from './pages/workspace/WorkspaceConsultation';
import DiagnosticEngine from './pages/workspace/DiagnosticEngine';
import WorkspaceOrders from './pages/workspace/WorkspaceOrders';
import WorkspaceFollowUp from './pages/workspace/WorkspaceFollowUp';

import { ToastProvider } from './components/ui/ToastProvider';

function App() {
  return (
    <ToastProvider>
      <Router>
        <Routes>
          {/* Public Routes */}
          <Route path="/" element={<Login />} />

          {/* Main Dashboard Layout */}
          <Route path="/dashboard" element={<DashboardLayout />}>
            <Route index element={<DoctorDashboard />} />
            <Route path="patients" element={<PatientRecord />} />
            <Route path="consultations" element={<Consultation />} />
            <Route path="orders" element={<Orders />} />
            <Route path="laboratories" element={<Laboratory />} />
            <Route path="appointments" element={<Appointments />} />
          </Route>
          
          {/* Patient Workspace Layout */}
          <Route path="/workspace/:patientId" element={<WorkspaceLayout />}>
            <Route index element={<Navigate to="overview" replace />} />
            <Route path="overview" element={<WorkspaceOverview />} />
            <Route path="consultation" element={<WorkspaceConsultation />} />
            <Route path="diagnostic-engine" element={<DiagnosticEngine />} />
            <Route path="orders" element={<WorkspaceOrders />} />
            <Route path="follow-up" element={<WorkspaceFollowUp />} />
          </Route>
        </Routes>
      </Router>
    </ToastProvider>
  );
}

export default App;
