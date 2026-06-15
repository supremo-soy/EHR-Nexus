import React, { useState } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { Activity, ArrowRight, Save } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';

export default function WorkspaceConsultation() {
  const { patient, formData, setFormData } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSave = () => {
    addToast('SOAP note saved to draft.', 'success');
  };

  const handleSignAndComplete = async () => {
    if (!formData?.subjective && !formData?.objective && !formData?.assessment && !formData?.plan) {
      addToast('Cannot sign an empty note.', 'error');
      return;
    }

    addToast('Signing consultation...', 'info');
    try {
      const { FrontendAPI } = await import('../../services/api');
      
      // Update patient profile with new vitals and problems if any exist
      if (formData.bp || formData.hr || formData.temp || formData.weight || formData.allergies || formData.problems) {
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

      const submissionData = {
        patientId: patient.id,
        soap: formData
      };
      
      await FrontendAPI.createConsultation(submissionData);
      addToast('Consultation completed successfully!', 'success');
      navigate('/dashboard/consultations');
    } catch (e) {
      console.error(e);
      addToast('Failed to sign consultation.', 'error');
    }
  };

  const handleRunEngine = () => {
    addToast('Analyzing symptoms...', 'info');
    navigate(`/workspace/${patient.id}/diagnostic-engine`);
  };

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 tracking-tight">Consultation</h1>
          <p className="text-slate-500 mt-1">Record clinical findings using the SOAP methodology.</p>
        </div>
        <div className="flex gap-3">
          <button 
            onClick={handleSignAndComplete}
            className="flex items-center gap-2 px-4 py-2 bg-emerald-600 text-white rounded-xl hover:bg-emerald-700 transition-colors shadow-sm font-bold"
          >
            Sign & Complete
          </button>
          <button 
            onClick={handleRunEngine}
            className="flex items-center gap-2 px-6 py-2 bg-gradient-to-r from-primary to-indigo-600 text-white rounded-xl hover:opacity-90 transition-all shadow-md shadow-primary/20 font-bold"
          >
            <Activity size={20} />
            Run Diagnostic Engine
            <ArrowRight size={18} className="ml-1" />
          </button>
        </div>
      </div>

      {/* Vitals & Context Section */}
      <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 mb-6">
        <h2 className="text-lg font-bold text-slate-800 mb-4 flex items-center gap-2">
          <Activity className="text-primary" size={20} />
          Vitals & Context Updates
        </h2>
        
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
          <div>
            <label className="text-xs font-bold text-slate-500 mb-1 block">Blood Pressure</label>
            <input type="text" name="bp" value={formData?.bp || ''} onChange={handleChange} placeholder="120/80" className="w-full bg-slate-50 border border-slate-200 rounded-lg p-2.5 text-sm focus:ring-2 focus:ring-primary/20 outline-none" />
          </div>
          <div>
            <label className="text-xs font-bold text-slate-500 mb-1 block">Heart Rate</label>
            <input type="text" name="hr" value={formData?.hr || ''} onChange={handleChange} placeholder="72 bpm" className="w-full bg-slate-50 border border-slate-200 rounded-lg p-2.5 text-sm focus:ring-2 focus:ring-primary/20 outline-none" />
          </div>
          <div>
            <label className="text-xs font-bold text-slate-500 mb-1 block">Temperature</label>
            <input type="text" name="temp" value={formData?.temp || ''} onChange={handleChange} placeholder="98.6 °F" className="w-full bg-slate-50 border border-slate-200 rounded-lg p-2.5 text-sm focus:ring-2 focus:ring-primary/20 outline-none" />
          </div>
          <div>
            <label className="text-xs font-bold text-slate-500 mb-1 block">Weight</label>
            <input type="text" name="weight" value={formData?.weight || ''} onChange={handleChange} placeholder="150 lbs" className="w-full bg-slate-50 border border-slate-200 rounded-lg p-2.5 text-sm focus:ring-2 focus:ring-primary/20 outline-none" />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="text-xs font-bold text-slate-500 mb-1 block">Active Problems (comma-separated)</label>
            <input type="text" name="problems" value={formData?.problems || ''} onChange={handleChange} placeholder="e.g. Type 2 Diabetes, Hypertension" className="w-full bg-slate-50 border border-slate-200 rounded-lg p-2.5 text-sm focus:ring-2 focus:ring-primary/20 outline-none" />
          </div>
          <div>
            <label className="text-xs font-bold text-slate-500 mb-1 block">Allergies (comma-separated)</label>
            <input type="text" name="allergies" value={formData?.allergies || ''} onChange={handleChange} placeholder="e.g. Penicillin, Peanuts" className="w-full bg-slate-50 border border-slate-200 rounded-lg p-2.5 text-sm focus:ring-2 focus:ring-primary/20 outline-none" />
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Subjective */}
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 flex flex-col">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800">Subjective</h2>
            <span className="text-xs font-bold text-primary bg-primary/10 px-2 py-1 rounded">S</span>
          </div>
          <p className="text-sm text-slate-500 mb-3">Patient's chief complaints and history of present illness.</p>
          <textarea 
            name="subjective"
            value={formData?.subjective || ''}
            onChange={handleChange}
            className="flex-1 w-full bg-slate-50 border border-slate-200 rounded-xl p-4 text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/50 resize-none min-h-[150px]"
            placeholder="Enter patient symptoms..."
          />
        </div>

        {/* Objective */}
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 flex flex-col">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800">Objective</h2>
            <span className="text-xs font-bold text-emerald-600 bg-emerald-100 px-2 py-1 rounded">O</span>
          </div>
          <p className="text-sm text-slate-500 mb-3">Measurable data, vital signs, physical exam findings.</p>
          <textarea 
            name="objective"
            value={formData?.objective || ''}
            onChange={handleChange}
            className="flex-1 w-full bg-slate-50 border border-slate-200 rounded-xl p-4 text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/50 resize-none min-h-[150px]"
            placeholder="Enter objective findings..."
          />
        </div>

        {/* Assessment */}
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 flex flex-col opacity-75 focus-within:opacity-100 transition-opacity">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800">Assessment</h2>
            <span className="text-xs font-bold text-amber-600 bg-amber-100 px-2 py-1 rounded">A</span>
          </div>
          <p className="text-sm text-slate-500 mb-3">Diagnosis or differential diagnoses based on findings.</p>
          <textarea 
            name="assessment"
            value={formData?.assessment || ''}
            onChange={handleChange}
            className="flex-1 w-full bg-slate-50 border border-slate-200 rounded-xl p-4 text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/50 resize-none min-h-[150px]"
            placeholder="Wait for Diagnostic Engine or enter manually..."
          />
        </div>

        {/* Plan */}
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-6 flex flex-col opacity-75 focus-within:opacity-100 transition-opacity">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800">Plan</h2>
            <span className="text-xs font-bold text-purple-600 bg-purple-100 px-2 py-1 rounded">P</span>
          </div>
          <p className="text-sm text-slate-500 mb-3">Treatments, medications, and further testing required.</p>
          <textarea 
            name="plan"
            value={formData?.plan || ''}
            onChange={handleChange}
            className="flex-1 w-full bg-slate-50 border border-slate-200 rounded-xl p-4 text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/50 resize-none min-h-[150px]"
            placeholder="Action plan will be finalized in Orders..."
          />
        </div>
      </div>
    </div>
  );
}
