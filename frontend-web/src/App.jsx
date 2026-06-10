import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import DashboardLayout from './layouts/DashboardLayout';
import DoctorDashboard from './pages/DoctorDashboard';
import PatientRecord from './pages/PatientRecord';
import Consultation from './pages/Consultation';
import Laboratory from './pages/Laboratory';
import Appointments from './pages/Appointments';
import Orders from './pages/Orders';

import { ToastProvider } from './components/ui/ToastProvider';

function App() {
  return (
    <ToastProvider>
      <Router>
        <Routes>
          <Route path="/" element={<DashboardLayout />}>
            <Route index element={<DoctorDashboard />} />
            <Route path="patients" element={<PatientRecord />} />
            <Route path="consultations" element={<Consultation />} />
            <Route path="orders" element={<Orders />} />
            <Route path="laboratories" element={<Laboratory />} />
            <Route path="appointments" element={<Appointments />} />
          </Route>
        </Routes>
      </Router>
    </ToastProvider>
  );
}

export default App;
