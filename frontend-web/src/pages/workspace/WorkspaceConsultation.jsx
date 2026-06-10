import React, { useState } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { Activity, ArrowRight, Save } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';

export default function WorkspaceConsultation() {
  const { patient } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();
  
  const [soapData, setSoapData] = useState({
    subjective: 'Patient complains of severe headaches for the past 3 days, accompanied by slight nausea. Pain is throbbing and localized to the frontal region. Light sensitivity reported.',
    objective: 'BP: 145/95 mmHg (elevated).\nHR: 88 bpm.\nTemp: 37.1 C.\nNo focal neurological deficits. Mild photophobia observed during examination.',
    assessment: '',
    plan: ''
  });

  const handleChange = (e) => {
    setSoapData({ ...soapData, [e.target.name]: e.target.value });
  };

  const handleSave = () => {
    addToast('SOAP note saved to draft.', 'success');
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
            onClick={handleSave}
            className="flex items-center gap-2 px-4 py-2 bg-white border border-slate-200 text-slate-700 rounded-xl hover:bg-slate-50 transition-colors shadow-sm font-medium"
          >
            <Save size={18} />
            Save Draft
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
            value={soapData.subjective}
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
            value={soapData.objective}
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
            value={soapData.assessment}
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
            value={soapData.plan}
            onChange={handleChange}
            className="flex-1 w-full bg-slate-50 border border-slate-200 rounded-xl p-4 text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary/50 resize-none min-h-[150px]"
            placeholder="Action plan will be finalized in Orders..."
          />
        </div>
      </div>
    </div>
  );
}
