import React, { useState } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { Calendar as CalendarIcon, Check } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import { useAuth } from '../../context/AuthContext';

import { FrontendAPI } from '../../services/api';

export default function WorkspaceFollowUp() {
  const { patient, formData, ordersMeds, ordersLabs } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { currentUser, userRole } = useAuth();
  
  // We need to know who the current doctor is to assign the appointment
  // The backend might already handle this, but let's send what we can.
  
  const [selectedDate, setSelectedDate] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const calculateDate = (range) => {
    const d = new Date();
    if (range === '1w') d.setDate(d.getDate() + 7);
    if (range === '2w') d.setDate(d.getDate() + 14);
    if (range === '1m') d.setMonth(d.getMonth() + 1);
    if (range === '3m') d.setMonth(d.getMonth() + 3);
    return d.toISOString().split('T')[0];
  };

  const handleComplete = async () => {
    if (isSubmitting) return;
    setIsSubmitting(true);
    try {
      await FrontendAPI.createConsultation({
        patientId: patient.id,
        soap: formData || { subjective: '', objective: '', assessment: '', plan: '' }
      });

      // Create Follow-up Appointment if selected
      if (selectedDate) {
        await FrontendAPI.createAppointment({
          patientId: patient.id,
          patientName: patient.name,
          doctorId: currentUser?.uid || 'unknown_doctor',
          doctorName: currentUser?.displayName || currentUser?.email || 'Unknown Doctor',
          date: calculateDate(selectedDate),
          time: '09:00 AM', // default time for follow-up
          type: 'Follow-up',
          status: 'confirmed'
        });
      }

      // Update patient profile with new vitals and problems if any exist
      if (formData && (formData.bp || formData.hr || formData.temp || formData.weight || formData.allergies || formData.problems)) {
        const patientUpdate = {};
        if (formData.bp || formData.hr || formData.temp || formData.weight) {
          patientUpdate.vitals = {
            ...patient.vitals,
            bp: formData.bp || patient.vitals?.bp,
            hr: formData.hr || patient.vitals?.hr,
            temp: formData.temp || patient.vitals?.temp,
            weight: formData.weight || patient.vitals?.weight
          };
        }
        if (formData.allergies) {
          patientUpdate.allergies = formData.allergies.split(',').map(s => s.trim()).filter(Boolean);
        }
        if (formData.problems) {
          patientUpdate.activeProblems = formData.problems.split(',').map(s => s.trim()).filter(Boolean);
        }
        await FrontendAPI.updatePatient(patient.id, patientUpdate);
      }
      if (ordersMeds && ordersMeds.length > 0) {
        for (const med of ordersMeds) {
          await FrontendAPI.createOrder({
            patientId: patient.id,
            patient: patient.name,
            type: 'Prescription',
            details: `${med.name} ${med.dosage || ''}`,
            priority: 'Routine',
            status: 'pending'
          });
        }
      }

      if (ordersLabs && ordersLabs.length > 0) {
        for (const lab of ordersLabs) {
          await FrontendAPI.createOrder({
            patientId: patient.id,
            patient: patient.name,
            type: 'Laboratory Request',
            details: lab.name,
            priority: lab.priority || 'Routine',
            status: 'pending'
          });
        }
      }

      addToast('Consultation and Orders successfully saved to record.', 'success');
      navigate('/dashboard');
    } catch (err) {
      console.error(err);
      addToast('Failed to save consultation records.', 'error');
      setIsSubmitting(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="text-center mb-10">
        <div className="w-20 h-20 bg-success/10 text-success rounded-full flex items-center justify-center mx-auto mb-4">
          <Check size={40} strokeWidth={3} />
        </div>
        <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Orders Finalized</h1>
        <p className="text-slate-500 dark:text-slate-400 mt-2 text-lg">Schedule a follow-up appointment or complete the session.</p>
      </div>

      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 p-8 max-w-xl mx-auto">
        <h2 className="text-xl font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2 mb-6">
          <CalendarIcon className="text-primary" size={24} />
          Schedule Follow-up
        </h2>
        
        <div className="space-y-4">
          <label className="block">
            <span className="text-sm font-bold text-slate-700 dark:text-slate-200 block mb-2">Select Date Range</span>
            <select 
              value={selectedDate}
              onChange={(e) => setSelectedDate(e.target.value)}
              className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-3 text-slate-700 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/50"
            >
              <option value="">No Follow-up Required</option>
              <option value="1w">In 1 Week</option>
              <option value="2w">In 2 Weeks</option>
              <option value="1m">In 1 Month</option>
              <option value="3m">In 3 Months</option>
            </select>
          </label>
        </div>

        <div className="mt-8 pt-6 border-t border-slate-100 dark:border-slate-700/60 flex gap-4">
          <button 
            onClick={() => navigate(`/workspace/${patient.id}/orders`)}
            className="px-6 py-3 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 rounded-xl hover:bg-slate-50 dark:bg-slate-800/50 transition-colors font-bold w-1/3"
          >
            Go Back
          </button>
          <button 
            onClick={handleComplete}
            disabled={isSubmitting}
            className={`flex-1 px-6 py-3 rounded-xl transition-all shadow-md font-bold text-white flex justify-center items-center gap-2 ${
              isSubmitting 
                ? 'bg-slate-400 cursor-not-allowed shadow-none' 
                : 'bg-primary hover:bg-primary/90 shadow-primary/20'
            }`}
          >
            {isSubmitting ? (
              <>
                <svg className="animate-spin -ml-1 mr-2 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                Saving...
              </>
            ) : (
              'Complete Session'
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
