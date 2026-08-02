import React, { useRef, useEffect } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { Save, CheckCircle, ClipboardList, ArrowLeft } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import RichTextEditor from '../../components/ui/RichTextEditor';
import { FrontendAPI } from '../../services/api';

export default function WorkspaceAssessment() {
  const { patient, formData, setFormData, aiData } = useOutletContext();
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
      if (formData?.subjective || formData?.objective || formData?.assessment || formData?.plan || formData?.finalDiagnosis) {
        addToast('Draft auto-saved locally.', 'info');
      }
    }, 3000);

    return () => clearTimeout(autoSaveTimerRef.current);
  }, [formData, addToast]);

  const handleSaveDraft = async () => {
    addToast('Saving draft...', 'info');
    try {
      const submissionData = {
        patientId: patient.id,
        status: 'Draft',
        finalDiagnosis: formData?.finalDiagnosis || '',
        aiData: aiData,
        soap: formData
      };
      
      if (formData?.id) {
         await FrontendAPI.updateConsultation(formData.id, submissionData);
      } else {
         const res = await FrontendAPI.createConsultation(submissionData);
         setFormData({...formData, id: res.consultation.id});
      }
      
      addToast('Draft saved successfully.', 'success');
    } catch (e) {
      console.error(e);
      addToast(e.message || 'Failed to save draft.', 'error');
    }
  };

  const handleFinalizeConsultation = async () => {
    if (!formData?.subjective || !formData?.objective || !formData?.assessment || !formData?.plan) {
      addToast('All SOAP fields (including Subjective/Objective in Clinical Notes) must be filled before finalizing.', 'error');
      return;
    }
    if (!formData?.finalDiagnosis) {
      addToast('Final Diagnosis is required before finalizing.', 'error');
      return;
    }

    addToast('Finalizing consultation...', 'info');
    try {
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
        status: 'Draft',
        finalDiagnosis: formData.finalDiagnosis,
        aiData: aiData,
        soap: formData
      };
      
      let consId = formData?.id;
      if (!consId) {
         const res = await FrontendAPI.createConsultation(submissionData);
         consId = res.consultation.id;
      } else {
         await FrontendAPI.updateConsultation(consId, submissionData);
      }
      
      await FrontendAPI.finalizeConsultation(consId);
      
      addToast('Consultation finalized successfully!', 'success');
      navigate('/dashboard/consultations');
    } catch (e) {
      console.error(e);
      addToast(e.message || 'Failed to finalize consultation.', 'error');
    }
  };

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500 pb-20">
      <div className="flex justify-between items-end mb-8">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <ClipboardList className="text-primary" size={24} />
            <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Assessment & Plan</h1>
          </div>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Provide your final assessment and management plan.</p>
        </div>
        <div className="flex gap-3">
          <button 
            onClick={() => navigate(`/workspace/${patient.id}/diagnostic-engine`)}
            className="flex items-center gap-2 px-4 py-2 bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 rounded-xl hover:bg-slate-200 dark:hover:bg-slate-700 transition-colors shadow-sm font-bold"
          >
            <ArrowLeft size={18} />
            Back to Diagnostics
          </button>
          <button 
            onClick={handleSaveDraft}
            className="flex items-center gap-2 px-4 py-2 bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200 rounded-xl hover:bg-slate-300 dark:hover:bg-slate-600 transition-colors shadow-sm font-bold"
          >
            <Save size={18} />
            Save Draft
          </button>
          <button 
            onClick={handleFinalizeConsultation}
            className="flex items-center gap-2 px-6 py-2 bg-emerald-600 text-white rounded-xl hover:bg-emerald-700 transition-all shadow-md shadow-emerald-600/20 font-bold"
          >
            <CheckCircle size={18} />
            Finalize Consultation
          </button>
        </div>
      </div>

      <div className="flex flex-col gap-6">
        {/* Assessment */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-all duration-300">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">ASSESSMENT</h2>
            <span className="text-xs font-bold text-amber-600 dark:text-amber-400 bg-amber-100 dark:bg-amber-900/30 px-2 py-1 rounded">A</span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-3">Diagnosis or differential diagnoses based on findings. You can use AI results as a starting point and edit as necessary.</p>
          <RichTextEditor 
            content={formData?.assessment}
            onChange={(val) => handleRichTextChange('assessment', val)}
            placeholder="Enter assessment..."
          />
        </div>

        {/* Plan */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-all duration-300">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">PLAN</h2>
            <span className="text-xs font-bold text-purple-600 dark:text-purple-400 bg-purple-100 dark:bg-purple-900/30 px-2 py-1 rounded">P</span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-3">Treatments, medications, testing, and follow-up instructions.</p>
          <RichTextEditor 
            content={formData?.plan}
            onChange={(val) => handleRichTextChange('plan', val)}
            placeholder="Enter management plan..."
          />
        </div>
        
        {/* FINAL DIAGNOSIS */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-md border-l-4 border-l-emerald-500 border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-all duration-300">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100 uppercase tracking-tight">FINAL DIAGNOSIS</h2>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-3">The official diagnosis for this consultation.</p>
          <input 
            type="text" 
            name="finalDiagnosis" 
            value={formData?.finalDiagnosis || ''} 
            onChange={handleChange} 
            placeholder="e.g. Community-Acquired Pneumonia" 
            className="w-full bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-xl p-4 text-base focus:ring-2 focus:ring-primary/20 outline-none transition-colors font-semibold" 
          />
        </div>
      </div>
    </div>
  );
}
