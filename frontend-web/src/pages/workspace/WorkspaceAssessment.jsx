import FinalDiagnosis from '../../components/workspace/FinalDiagnosis';
import { useLocation, useNavigate, useOutletContext } from 'react-router-dom';
import { Save, ClipboardList, ArrowLeft, ArrowRight, LoaderCircle } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import RichTextEditor from '../../components/ui/RichTextEditor';
import { useEffect, useRef, useState } from 'react';

export default function WorkspaceAssessment() {
  const { patient, formData, setFormData, draft, aiData } = useOutletContext();
  const navigate = useNavigate();
  const location = useLocation();
  const { addToast } = useToast();
  const [busy, setBusy] = useState(false), [continuing, setContinuing] = useState(false); // which button started the save
  const saving = useRef(false), mounted = useRef(false);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  const ready = draft.ready && !draft.recoverableDraft && !draft.conflict && !formData.completionCommand;

  const handleRichTextChange = (field, htmlContent) => {
    setFormData(prev => ({ ...prev, [field]: htmlContent }));
  };

  const save = async proceed => {
    if (saving.current || !ready) return;
    saving.current = true; setBusy(true); setContinuing(Boolean(proceed));
    try {
      const result = await draft.saveDraft();
      if (!mounted.current) return;
      if (result?.isCurrent === false) throw new Error('New edits arrived while saving. Review and save again before continuing.');
      addToast('Assessment saved to your private server draft.', 'success');
      if (proceed) navigate(`/workspace/${patient.id}/orders${location.search}`);
    } catch (e) {
      if (mounted.current) addToast(e.message || 'Failed to save draft.', 'error');
    } finally { saving.current = false; if (mounted.current) { setBusy(false); setContinuing(false); } }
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
            aria-busy={busy && !continuing || undefined}
            disabled={busy || !ready}
            className="flex items-center gap-2 px-4 py-2 bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200 rounded-xl hover:bg-slate-300 dark:hover:bg-slate-600 transition-colors shadow-xs font-bold"
          >
            {busy && !continuing
              ? <LoaderCircle size={18} aria-hidden="true" className="animate-spin motion-reduce:animate-none" />
              : <Save size={18} aria-hidden="true" />}
            {busy && !continuing ? 'Saving...' : 'Save Draft'}
          </button>
          <button type="button" disabled={busy || !ready} onClick={() => save(true)} aria-busy={continuing || undefined}
            className="flex items-center gap-2 rounded-xl bg-primary px-6 py-2 font-bold text-white shadow-md transition-all duration-150 hover:bg-primary/90 active:scale-95 disabled:cursor-wait motion-reduce:transition-none motion-reduce:active:scale-100">
            {continuing ? <>
              <LoaderCircle size={18} aria-hidden="true" className="animate-spin motion-reduce:animate-none" />
              <span role="status">Saving, then opening orders…</span>
            </> : <>Proceed to Orders &amp; Labs<ArrowRight size={18} aria-hidden="true" /></>}
          </button>
        </div>
      </div>

      <div inert={busy || !ready || undefined} className="flex flex-col gap-6">
        {/* Assessment */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-100 dark:border-slate-700 p-6 flex flex-col transition-all duration-300">
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-lg font-bold text-slate-800 dark:text-slate-100">ASSESSMENT</h2>
            <span className="text-xs font-bold text-slate-600 dark:text-slate-400 bg-slate-100 dark:bg-slate-900/30 px-2 py-1 rounded-sm">A</span>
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

        <FinalDiagnosis aiData={aiData} patientId={patient.id} formData={formData} setFormData={setFormData}/>
      </div>
    </div>
  );
}
