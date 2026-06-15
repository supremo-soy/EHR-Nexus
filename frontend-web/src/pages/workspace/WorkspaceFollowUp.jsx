import React, { useState } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { Calendar as CalendarIcon, Check } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';

import { FrontendAPI } from '../../services/api';

export default function WorkspaceFollowUp() {
  const { patient, formData, ordersMeds, ordersLabs } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();
  
  const [selectedDate, setSelectedDate] = useState('');

  const handleComplete = async () => {
    try {
      if (formData && (formData.subjective || formData.objective || formData.assessment || formData.plan)) {
        await FrontendAPI.createConsultation({
          patientId: patient.id,
          soap: formData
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
    }
  };

  return (
    <div className="max-w-3xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="text-center mb-10">
        <div className="w-20 h-20 bg-success/10 text-success rounded-full flex items-center justify-center mx-auto mb-4">
          <Check size={40} strokeWidth={3} />
        </div>
        <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Orders Finalized</h1>
        <p className="text-slate-500 mt-2 text-lg">Schedule a follow-up appointment or complete the session.</p>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8 max-w-xl mx-auto">
        <h2 className="text-xl font-bold text-slate-800 flex items-center gap-2 mb-6">
          <CalendarIcon className="text-primary" size={24} />
          Schedule Follow-up
        </h2>
        
        <div className="space-y-4">
          <label className="block">
            <span className="text-sm font-bold text-slate-700 block mb-2">Select Date Range</span>
            <select 
              value={selectedDate}
              onChange={(e) => setSelectedDate(e.target.value)}
              className="w-full bg-slate-50 border border-slate-200 rounded-xl px-4 py-3 text-slate-700 focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/50"
            >
              <option value="">No Follow-up Required</option>
              <option value="1w">In 1 Week</option>
              <option value="2w">In 2 Weeks</option>
              <option value="1m">In 1 Month</option>
              <option value="3m">In 3 Months</option>
            </select>
          </label>
        </div>

        <div className="mt-8 pt-6 border-t border-slate-100 flex gap-4">
          <button 
            onClick={() => navigate(`/workspace/${patient.id}/orders`)}
            className="px-6 py-3 bg-white border border-slate-200 text-slate-700 rounded-xl hover:bg-slate-50 transition-colors font-bold w-1/3"
          >
            Go Back
          </button>
          <button 
            onClick={handleComplete}
            className="flex-1 px-6 py-3 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold"
          >
            Complete Session
          </button>
        </div>
      </div>
    </div>
  );
}
