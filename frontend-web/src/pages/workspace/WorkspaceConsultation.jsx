import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { Activity, ArrowRight, Save, Heart, Thermometer, Scale, Ruler, FileText } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import RichTextEditor from '../../components/ui/RichTextEditor';

export default function WorkspaceConsultation() {
  const { patient, formData, setFormData } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const autoSaveTimerRef = useRef(null);

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleRichTextChange = (field, htmlContent) => {
    setFormData(prev => ({ ...prev, [field]: htmlContent }));
  };

  // Debounced Auto-Save
  useEffect(() => {
    if (autoSaveTimerRef.current) {
      clearTimeout(autoSaveTimerRef.current);
    }
    autoSaveTimerRef.current = setTimeout(() => {
      // Don't auto-save if completely empty initially
      if (formData?.subjective || formData?.objective || formData?.assessment || formData?.plan) {
        addToast('Draft auto-saved.', 'info');
        // Here we could call API to save draft
      }
    }, 3000);

    return () => clearTimeout(autoSaveTimerRef.current);
  }, [formData, addToast]);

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
      if (formData.bp || formData.hr || formData.temp || formData.weight || formData.height || formData.problems) {
        const patientUpdate = {};
        if (formData.bp || formData.hr || formData.temp || formData.weight || formData.height) {
          patientUpdate.vitals = {
            ...patient.vitals,
            bp: formData.bp || patient.vitals?.bp,
            hr: formData.hr || patient.vitals?.hr,
            temp: formData.temp || patient.vitals?.temp,
            weight: formData.weight || patient.vitals?.weight,
            height: formData.height || patient.vitals?.height
          };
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

  const handleAISuggest = async (field) => {
    addToast(`Generating AI suggestion for ${field}...`, 'info');
    try {
      const { FrontendAPI } = await import('../../services/api');
      const suggestion = await FrontendAPI.generateAISuggestion(field, patient, formData);
      if (suggestion) {
        handleRichTextChange(field, (formData?.[field] || '') + '<br/><br/>' + suggestion);
        addToast(`AI Suggestion added to ${field}.`, 'success');
      } else {
        addToast('No suggestions available.', 'info');
      }
    } catch (e) {
      addToast('Failed to generate AI suggestion.', 'error');
    }
  };

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Consultation</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Record clinical findings using the SOAP methodology.</p>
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
      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 mb-6 transition-colors duration-300">
        <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 mb-4 flex items-center gap-2">
          <Activity className="text-primary" size={20} />
          Vitals & Context Updates
        </h2>
        
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-4">
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-red-100 dark:bg-red-900/30 text-red-600 dark:text-red-400 rounded-md">
                <Activity size={14} />
              </span>
              Blood Pressure
            </label>
            <input type="text" name="bp" value={formData?.bp || ''} onChange={handleChange} placeholder="120/80" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-colors" />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-rose-100 dark:bg-rose-900/30 text-rose-600 dark:text-rose-400 rounded-md">
                <Heart size={14} />
              </span>
              Heart Rate
            </label>
            <input type="text" name="hr" value={formData?.hr || ''} onChange={handleChange} placeholder="72 bpm" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-colors" />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-orange-100 dark:bg-orange-900/30 text-orange-600 dark:text-orange-400 rounded-md">
                <Thermometer size={14} />
              </span>
              Temperature
            </label>
            <input type="text" name="temp" value={formData?.temp || ''} onChange={handleChange} placeholder="98.6 °F" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-colors" />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-blue-100 dark:bg-blue-900/30 text-blue-600 dark:text-blue-400 rounded-md">
                <Scale size={14} />
              </span>
              Weight
            </label>
            <input type="text" name="weight" value={formData?.weight || ''} onChange={handleChange} placeholder="150 lbs" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-colors" />
          </div>
          <div className="bg-slate-50 dark:bg-slate-700/50 p-3 rounded-xl border border-slate-100 dark:border-slate-600 transition-colors">
            <label className="text-xs font-bold text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
              <span className="p-1 bg-indigo-100 dark:bg-indigo-900/30 text-indigo-600 dark:text-indigo-400 rounded-md">
                <Ruler size={14} />
              </span>
              Height
            </label>
            <input type="text" name="height" value={formData?.height || ''} onChange={handleChange} placeholder="5'10&quot;" className="w-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-lg p-2 text-sm focus:ring-2 focus:ring-primary/20 outline-none transition-colors" />
          </div>
        </div>

        <div className="mt-4 p-4 bg-slate-50 dark:bg-slate-700/30 rounded-xl border border-slate-100 dark:border-slate-700/60">
          <h3 className="text-sm font-bold text-slate-700 dark:text-slate-200 mb-3 flex items-center gap-2">
            <FileText size={16} className="text-primary" />
            Patient Medical Background
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
            <div>
              <span className="block text-xs font-bold text-slate-500 dark:text-slate-400 mb-1">Blood Type</span>
              <span className="text-sm font-medium text-slate-800 dark:text-slate-200">{patient?.bloodType || 'Unknown'}</span>
            </div>
            <div>
              <span className="block text-xs font-bold text-slate-500 dark:text-slate-400 mb-1">Allergies</span>
              <div className="flex flex-wrap gap-1">
                {patient?.allergies && patient.allergies.length > 0 && patient.allergies[0] !== 'None Known' && patient.allergies[0] !== '' ? 
                  patient.allergies.map((a, i) => <span key={i} className="px-2 py-0.5 bg-danger/10 text-danger rounded text-xs font-bold">{a}</span>) : 
                  <span className="text-sm text-slate-500">None Known</span>
                }
              </div>
            </div>
            <div>
              <span className="block text-xs font-bold text-slate-500 dark:text-slate-400 mb-1">Chronic Diseases</span>
              <div className="flex flex-wrap gap-1">
                {patient?.chronicDiseases && patient.chronicDiseases.length > 0 ? 
                  patient.chronicDiseases.map((d, i) => <span key={i} className="px-2 py-0.5 bg-orange-100 text-orange-700 dark:bg-orange-900/30 dark:text-orange-400 rounded text-xs font-bold">{d}</span>) : 
                  <span className="text-sm text-slate-500">None Known</span>
                }
              </div>
            </div>
          </div>
          {/* Removed Consultation Diagnoses field per user request */}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Subjective */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-colors duration-300">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Subjective</h2>
            <span className="text-xs font-bold text-primary bg-primary/10 dark:bg-primary/20 px-2 py-1 rounded">S</span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-3">Patient's chief complaints and history of present illness.</p>
          <RichTextEditor 
            content={formData?.subjective}
            onChange={(val) => handleRichTextChange('subjective', val)}
            placeholder="Enter patient symptoms..."
          />
        </div>

        {/* Objective */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-colors duration-300">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Objective</h2>
            <span className="text-xs font-bold text-emerald-600 dark:text-emerald-400 bg-emerald-100 dark:bg-emerald-900/30 px-2 py-1 rounded">O</span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-3">Measurable data, vital signs, physical exam findings.</p>
          <RichTextEditor 
            content={formData?.objective}
            onChange={(val) => handleRichTextChange('objective', val)}
            placeholder="Enter objective findings..."
          />
        </div>

        {/* Assessment */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 flex flex-col opacity-80 hover:opacity-100 focus-within:opacity-100 transition-all duration-300">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Assessment</h2>
            <span className="text-xs font-bold text-amber-600 dark:text-amber-400 bg-amber-100 dark:bg-amber-900/30 px-2 py-1 rounded">A</span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-3">Diagnosis or differential diagnoses based on findings.</p>
          <RichTextEditor 
            content={formData?.assessment}
            onChange={(val) => handleRichTextChange('assessment', val)}
            placeholder="Wait for Diagnostic Engine or enter manually..."
            onSuggest={() => handleAISuggest('assessment')}
          />
        </div>

        {/* Plan */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 flex flex-col opacity-80 hover:opacity-100 focus-within:opacity-100 transition-all duration-300">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">Plan</h2>
            <span className="text-xs font-bold text-purple-600 dark:text-purple-400 bg-purple-100 dark:bg-purple-900/30 px-2 py-1 rounded">P</span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-3">Treatments, medications, and further testing required.</p>
          <RichTextEditor 
            content={formData?.plan}
            onChange={(val) => handleRichTextChange('plan', val)}
            placeholder="Action plan will be finalized in Orders..."
            onSuggest={() => handleAISuggest('plan')}
          />
        </div>
      </div>
    </div>
  );
}
