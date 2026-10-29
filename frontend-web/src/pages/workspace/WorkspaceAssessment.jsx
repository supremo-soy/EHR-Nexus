import { useLocation, useNavigate, useOutletContext } from 'react-router-dom';
import { Save, ClipboardList, ArrowLeft, ArrowRight } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import RichTextEditor from '../../components/ui/RichTextEditor';
import { useEffect, useRef, useState } from 'react';

export default function WorkspaceAssessment() {
  const { patient, formData, setFormData, draft } = useOutletContext();
  const navigate = useNavigate();
  const location = useLocation();
  const { addToast } = useToast();
  const [busy, setBusy] = useState(false);
  const saving = useRef(false), mounted = useRef(false);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  const ready = draft.ready && !draft.recoverableDraft && !draft.conflict && !formData.completionCommand;

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(previous => ({ ...previous, [name]: value }));
  };

  const handleRichTextChange = (field, htmlContent) => {
    setFormData(prev => ({ ...prev, [field]: htmlContent }));
  };

  const save = async proceed => {
    if (saving.current || !ready) return;
    saving.current = true; setBusy(true);
    try {
      const result = await draft.saveDraft();
      if (!mounted.current) return;
      if (result?.isCurrent === false) throw new Error('New edits arrived during saving. Review and save again before continuing.');
      addToast('Assessment saved to your private server draft.', 'success');
      if (proceed) navigate(`/workspace/${patient.id}/orders${location.search}`);
    } catch (e) {
      if (mounted.current) addToast(e.message || 'Failed to save draft.', 'error');
    } finally { saving.current = false; if (mounted.current) setBusy(false); }
  };

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500 pb-20">
      <div className="flex flex-wrap gap-3 justify-between items-end mb-8">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <ClipboardList className="text-primary" size={24} />
            <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Assessment & Plan</h1>
          </div>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Provide your final assessment and management plan.</p>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            disabled={busy}
            onClick={() => navigate(`/workspace/${patient.id}/consultation${location.search}`)}
            className="flex items-center gap-2 px-4 py-2 bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 rounded-xl hover:bg-slate-200 dark:hover:bg-slate-700 transition-colors shadow-xs font-bold"
          >
            <ArrowLeft size={18} />
            Back to Clinical Notes
          </button>
          <button
            onClick={() => save(false)}
            disabled={busy || !ready}
            className="flex items-center gap-2 px-4 py-2 bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200 rounded-xl hover:bg-slate-300 dark:hover:bg-slate-600 transition-colors shadow-xs font-bold"
          >
            <Save size={18} />
            {busy ? 'Saving...' : 'Save Draft'}
          </button>
          <button
            onClick={() => save(true)}
            disabled={busy || !ready}
            className="flex items-center gap-2 px-6 py-2 bg-primary text-white rounded-xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 font-bold"
          >
            Proceed to Orders & Labs
            <ArrowRight size={18} />
          </button>
        </div>
      </div>

      <div inert={busy || !ready || undefined} className="flex flex-col gap-6">
        {/* Assessment */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-all duration-300">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">ASSESSMENT</h2>
            <span className="text-xs font-bold text-amber-600 dark:text-amber-400 bg-amber-100 dark:bg-amber-900/30 px-2 py-1 rounded-sm">A</span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mb-3">Diagnosis or differential diagnoses based on findings. You can use AI results as a starting point and edit as necessary.</p>
          <RichTextEditor
            content={formData?.assessment}
            onChange={(val) => handleRichTextChange('assessment', val)}
            placeholder="Enter assessment..."
          />
        </div>

        {/* Plan */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-all duration-300">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">PLAN</h2>
            <span className="text-xs font-bold text-purple-600 dark:text-purple-400 bg-purple-100 dark:bg-purple-900/30 px-2 py-1 rounded-sm">P</span>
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
            aria-label="Final diagnosis" name="finalDiagnosis"
            value={formData?.finalDiagnosis || ''}
            onChange={handleChange}
            placeholder="e.g. Community-Acquired Pneumonia"
            className="w-full bg-slate-50 dark:bg-slate-900 border border-slate-300 dark:border-slate-600 text-slate-800 dark:text-slate-200 rounded-xl p-4 text-base focus:ring-2 focus:ring-primary/20 outline-hidden transition-colors font-semibold"
          />
        </div>
      </div>
    </div>
  );
}
