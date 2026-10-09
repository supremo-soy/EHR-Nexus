import { useState, useEffect, useCallback, useMemo } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import {
  Calendar as CalendarIcon,
  Check,
  Save,
  ArrowLeft,
  FileSignature
} from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import { useAuth } from '../../context/AuthContext';
import Modal from '../../components/ui/Modal';
import { FrontendAPI } from '../../services/api';

import PrescriptionNotePad from '../../components/consultations/PrescriptionNotePad';
import PrescribingReview from '../../components/consultations/PrescribingReview';
import { completionPatientUpdate, proposedMedications } from '../../utils/clinicalCommands';
import { formatClinicalAge } from '../../utils/clinicalFormatters';

export default function WorkspaceFollowUp() {
  const { patient, formData, setFormData, ordersMeds, setOrdersMeds, ordersLabs, draft } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { currentUser, userRole } = useAuth();

  const selectedDate = formData.followUpInterval || '';
  const setSelectedDate = value => setFormData(previous => ({ ...previous, followUpInterval: value }));
  const followUpTime = formData.followUpTime || '';
  const setFollowUpTime = value => setFormData(previous => ({ ...previous, followUpTime: value }));
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSavingNote, setIsSavingNote] = useState(false);
  const [doctorProfile, setDoctorProfile] = useState(null);
  const proposed = useMemo(() => proposedMedications(ordersMeds), [ordersMeds]);
  const patientChanges = completionPatientUpdate(patient, formData);
  const reviewKey = JSON.stringify([patient.id, proposed, patientChanges]);
  const stableChanges = useMemo(() => JSON.parse(reviewKey)[2], [reviewKey]);
  const reviewChanged = useCallback(review => setFormData(previous => ({ ...previous, medicationReview: review })), [setFormData]);

  // Fetch doctor profile to get signatureUrl
  useEffect(() => {
    FrontendAPI.getProfile && FrontendAPI.getProfile()
      .then(res => setDoctorProfile(res?.profile || res))
      .catch(() => {});
  }, []);

  // Modal State for adding a new prescription on the Doctor's Note
  const [isAddMedModalOpen, setIsAddMedModalOpen] = useState(false);
  const [newMedName, setNewMedName] = useState('');
  const [newMedDosage, setNewMedDosage] = useState('');
  const [newMedFrequency, setNewMedFrequency] = useState('Twice daily');
  const [newMedDuration, setNewMedDuration] = useState('7 days');

  const currentDateStr = new Date().toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric'
  });

  const rxId = formData?.id ? `RX-${formData.id}` : 'Assigned when signed';

  const doctorName = currentUser?.displayName || currentUser?.email || 'Dr. Healthcare Provider';

  const calculateDate = (range) => {
    const d = new Date();
    if (range === '1w') d.setDate(d.getDate() + 7);
    if (range === '2w') d.setDate(d.getDate() + 14);
    if (range === '1m') d.setMonth(d.getMonth() + 1);
    if (range === '3m') d.setMonth(d.getMonth() + 3);
    return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Manila', year: 'numeric', month: '2-digit', day: '2-digit' }).format(d);
  };

  // Add a new medication directly on the Doctor's Note Rx pad
  const handleAddMedication = (e) => {
    e.preventDefault();
    if (!newMedName.trim()) {
      addToast('Medication name is required.', 'error');
      return;
    }
    const newMed = {
      id: Date.now(),
      name: newMedName.trim(),
      dosage: newMedDosage.trim(),
      frequency: newMedFrequency,
      duration: newMedDuration
    };
    setOrdersMeds(prev => [...(prev || []), newMed]);
    setIsAddMedModalOpen(false);
    setNewMedName('');
    setNewMedDosage('');
    setNewMedFrequency('Twice daily');
    setNewMedDuration('7 days');
    addToast(`${newMedName} added to Doctor's Note.`, 'success');
  };

  // Remove a medication from Doctor's Note Rx pad
  const handleRemoveMedication = (id) => {
    setOrdersMeds(prev => (prev || []).filter(m => m.id !== id));
    addToast('Medication removed from Doctor\'s Note.', 'info');
  };

  // Save / Update Doctor's Note
  const handleSaveDoctorNote = async () => {
    if (isSavingNote) return;
    setIsSavingNote(true);
    addToast('Saving Doctor\'s Note...', 'info');
    try {
      await draft.saveDraft();
      addToast('Private note and proposed orders saved. They will be issued when signed.', 'success');
    } catch (e) {
      console.error(e);
      addToast('Failed to save Doctor\'s Note.', 'error');
    } finally {
      setIsSavingNote(false);
    }
  };

  // Final session completion
  const handleComplete = async () => {
    if (isSubmitting) return;
    setIsSubmitting(true);
    try {
      const soap = Object.fromEntries(['subjective', 'objective', 'assessment', 'plan'].map(key => [key, formData[key] || '']));
      const patientUpdate = patientChanges;
      if (selectedDate && !followUpTime) throw new Error('Choose a follow-up time before signing.');
      const command = formData.completionCommand || {
        idempotencyKey: crypto.randomUUID(), patientId: patient.id,
        ...(formData.id ? { consultationId: formData.id, expectedRevision: formData.revision } : {}),
        ...(formData.appointmentId ? { appointmentId: formData.appointmentId } : {}),
        soap, finalDiagnosis: formData.finalDiagnosis || '', patientUpdate,
        medications: proposed,
        ...(proposed.length ? { medicationReview: formData.medicationReview } : {}),
        labs: (ordersLabs || []).map(({ name, priority }) => ({ name, priority })),
        ...(selectedDate ? { followUp: { date: calculateDate(selectedDate), time: followUpTime } } : {})
      };
      // Preserve the exact command for ambiguous network failures and retries.
      setFormData(previous => ({ ...previous, completionCommand: command }));
      await draft.saveDraft({ ...formData, completionCommand: command });
      const result = await FrontendAPI.completeEncounter(command, currentUser.uid);
      if (result.completion?.status !== 'Finalized') throw new Error('Signing was not acknowledged. Retry this completion.');
      try { await draft.clearDraft(); } catch { addToast('Encounter signed. Private draft cleanup failed; discard the recovered draft on your next visit.', 'info'); }
      addToast(result.completion.documentStatus === 'pending' ? 'Encounter signed and records saved. Prescription PDF is pending; generate it from Orders.' : 'Encounter signed and records saved.', 'success');
      navigate('/dashboard');
    } catch (err) {
      if ([400, 401, 403, 404, 409, 422].includes(err.status)) setFormData(previous => ({ ...previous, completionCommand: undefined }));
      console.error(err);
      addToast(err.message || 'Signing failed. No completion was confirmed.', 'error');
      setIsSubmitting(false);
    }
  };

  if (userRole !== 'Doctor') {
    return <p role="status">A doctor must review and sign the consultation. You can prepare a private draft in Assessment & Plan.</p>;
  }

  return (
    <div className="max-w-4xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500 pb-20 space-y-8">

      {/* Top Section Header */}
      <div className="flex justify-between items-center bg-white dark:bg-slate-800 p-6 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 tracking-tight flex items-center gap-2">
            <FileSignature className="text-primary" size={24} />
            Doctor's Prescription Note & Session Finalization
          </h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1 text-sm">
            Review your prescription note pad, edit medications, and complete the consultation.
          </p>
        </div>

        <button
          type="button"
          onClick={handleSaveDoctorNote}
          disabled={isSavingNote}
          className="flex items-center gap-2 px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-sm font-bold transition-all shadow-md shadow-emerald-600/20"
        >
          <Save size={16} /> {isSavingNote ? 'Saving Note...' : 'Save / Update Note'}
        </button>
      </div>

      {/* REUSABLE OFFICIAL DOCTOR'S PRESCRIPTION NOTE PAD */}
      <PrescriptionNotePad
        doctorName={doctorName}
        specialty="Internal Medicine"
        date={currentDateStr}
        rxId={rxId}
        patientName={patient?.name}
        patientId={patient?.mrn || 'N/A'}
        patientAge={formatClinicalAge(patient)}
        patientGender={patient?.gender || 'Unknown'}
        medications={ordersMeds}
        isEditable={true}
        onAddMedication={() => setIsAddMedModalOpen(true)}
        onRemoveMedication={handleRemoveMedication}
        onSaveNote={handleSaveDoctorNote}
        isSaving={isSavingNote}
        showDownloadButton={false}
        signatureUrl={doctorProfile?.signatureUrl || null}
      />

      {proposed.length > 0 && !formData.completionCommand && <PrescribingReview key={reviewKey} patientId={patient.id} medications={proposed} patientUpdate={stableChanges} onChange={reviewChanged} />}
      {formData.completionCommand && <p role="status">A saved signing command is pending. Retry it unchanged to resolve its status.</p>}

      {/* FOLLOW-UP SCHEDULING SECTION (PLACED AT THE BOTTOM OF DOCTOR'S NOTE) */}
      <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 p-8 max-w-3xl mx-auto">
        <h3 className="text-lg font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2 mb-4">
          <CalendarIcon className="text-primary" size={22} />
          Schedule Follow-up Appointment
        </h3>

        <div className="space-y-4">
          <label className="block">
            <span className="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider block mb-2">
              Select Follow-up Date Range
            </span>
            <select
              value={selectedDate}
              onChange={(e) => setSelectedDate(e.target.value)}
              className="w-full bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-3 text-slate-800 dark:text-slate-100 font-semibold focus:outline-none focus:ring-2 focus:ring-primary/20 shadow-sm"
            >
              <option value="">No Follow-up Required</option>
              <option value="1w">In 1 Week</option>
              <option value="2w">In 2 Weeks</option>
              <option value="1m">In 1 Month</option>
              <option value="3m">In 3 Months</option>
            </select>            {selectedDate && <label className="block mt-3 text-sm">Follow-up time (Asia/Manila)
              <input type="time" value={followUpTime} onChange={e => setFollowUpTime(e.target.value)} className="block border rounded p-2 mt-1" required />
              <span className="text-slate-500">Availability is checked when signing. Choose an available working-day slot.</span>
            </label>}

          </label>
        </div>

        {/* ACTION NAVIGATION BUTTONS */}
        <div className="mt-8 pt-6 border-t border-slate-100 dark:border-slate-700 flex gap-4">
          <button
            type="button"
            onClick={() => navigate(`/workspace/${patient.id}/orders${window.location.search}`)}
            className="px-6 py-3 bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200 rounded-xl hover:bg-slate-200 dark:hover:bg-slate-600 transition-colors font-bold flex items-center justify-center gap-2 shadow-sm w-1/3"
          >
            <ArrowLeft size={18} />
            Go Back
          </button>
          <button
            type="button"
            onClick={handleComplete}
            disabled={isSubmitting}
            className={`flex-1 px-6 py-3 rounded-xl transition-all shadow-md font-bold text-white flex justify-center items-center gap-2 ${
              isSubmitting
                ? 'bg-slate-400 cursor-not-allowed shadow-none'
                : 'bg-emerald-600 hover:bg-emerald-700 shadow-emerald-600/20'
            }`}
          >
            {isSubmitting ? (
              <>
                <svg className="animate-spin -ml-1 mr-2 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                </svg>
                Finalizing Session...
              </>
            ) : (
              <>
                <Check size={20} />
                Complete Session & Finalize
              </>
            )}
          </button>
        </div>
      </div>

      {/* ADD MEDICATION MODAL */}
      <Modal
        isOpen={isAddMedModalOpen}
        onClose={() => setIsAddMedModalOpen(false)}
        title="Add Prescription to Doctor's Note"
        width="max-w-md"
      >
        <form onSubmit={handleAddMedication} className="p-6 space-y-4">
          <div>
            <label htmlFor="WorkspaceFollowUp-newMedName" className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">
              Medication Name
            </label>
            <input
              type="text"
              value={newMedName} id="WorkspaceFollowUp-newMedName"
              onChange={(e) => setNewMedName(e.target.value)}
              placeholder="e.g. Paracetamol, Amoxicillin"
              className="w-full bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-primary/20"
              required
            />
          </div>
          <div>
            <label htmlFor="WorkspaceFollowUp-newMedDosage" className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">
              Dosage / Strength
            </label>
            <input
              type="text"
              value={newMedDosage} id="WorkspaceFollowUp-newMedDosage"
              onChange={(e) => setNewMedDosage(e.target.value)}
              placeholder="e.g. 500mg, 10ml"
              className="w-full bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-primary/20"
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="WorkspaceFollowUp-newMedFrequency" className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">
                Frequency
              </label>
              <select
                value={newMedFrequency} id="WorkspaceFollowUp-newMedFrequency"
                onChange={(e) => setNewMedFrequency(e.target.value)}
                className="w-full bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-3 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-primary/20 text-sm"
              >
                <option value="Once daily">Once daily</option>
                <option value="Twice daily">Twice daily</option>
                <option value="Three times daily">Three times daily</option>
                <option value="Four times daily">Four times daily</option>
                <option value="Every 4 hours">Every 4 hours</option>
                <option value="Every 6 hours">Every 6 hours</option>
                <option value="As needed (PRN)">As needed (PRN)</option>
              </select>
            </div>
            <div>
              <label htmlFor="WorkspaceFollowUp-newMedDuration" className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">
                Duration
              </label>
              <select
                value={newMedDuration} id="WorkspaceFollowUp-newMedDuration"
                onChange={(e) => setNewMedDuration(e.target.value)}
                className="w-full bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-3 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-primary/20 text-sm"
              >
                <option value="3 days">3 days</option>
                <option value="5 days">5 days</option>
                <option value="7 days">7 days</option>
                <option value="10 days">10 days</option>
                <option value="14 days">14 days</option>
                <option value="30 days">30 days</option>
                <option value="Ongoing">Ongoing</option>
              </select>
            </div>
          </div>
          <div className="pt-4 border-t border-slate-100 dark:border-slate-700 flex gap-3">
            <button
              type="button"
              onClick={() => setIsAddMedModalOpen(false)}
              className="w-1/2 py-2.5 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold rounded-xl hover:bg-slate-50 dark:hover:bg-slate-700 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="w-1/2 py-2.5 bg-primary text-white font-bold rounded-xl hover:bg-primary/90 transition-colors shadow-md shadow-primary/10"
            >
              Add Prescription
            </button>
          </div>
        </form>
      </Modal>

    </div>
  );
}
