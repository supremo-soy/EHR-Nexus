import React, { useState, useEffect } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import { 
  Calendar as CalendarIcon, 
  Check, 
  Pill, 
  Plus, 
  Trash2, 
  Save, 
  Microscope, 
  ArrowLeft,
  Edit2,
  FileSignature
} from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import { useAuth } from '../../context/AuthContext';
import Modal from '../../components/ui/Modal';
import { FrontendAPI } from '../../services/api';

import PrescriptionNotePad from '../../components/consultations/PrescriptionNotePad';
import { formatClinicalAge } from '../../utils/clinicalFormatters';

export default function WorkspaceFollowUp() {
  const { patient, formData, setFormData, ordersMeds, setOrdersMeds, ordersLabs, setOrdersLabs } = useOutletContext();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const { currentUser } = useAuth();
  
  const [selectedDate, setSelectedDate] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isSavingNote, setIsSavingNote] = useState(false);
  const [doctorProfile, setDoctorProfile] = useState(null);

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

  const rxId = formData?.id 
    ? `RX-${formData.id.substring(0, 10).toUpperCase()}` 
    : `RX-${Math.floor(1000000000 + Math.random() * 9000000000)}`;

  const doctorName = currentUser?.displayName || currentUser?.email || 'Dr. Healthcare Provider';

  const calculateDate = (range) => {
    const d = new Date();
    if (range === '1w') d.setDate(d.getDate() + 7);
    if (range === '2w') d.setDate(d.getDate() + 14);
    if (range === '1m') d.setMonth(d.getMonth() + 1);
    if (range === '3m') d.setMonth(d.getMonth() + 3);
    return d.toISOString().split('T')[0];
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
      let consId = formData?.id;
      const submissionData = {
        patientId: patient.id,
        status: 'Draft',
        finalDiagnosis: formData?.finalDiagnosis || '',
        soap: formData || { subjective: '', objective: '', assessment: '', plan: '' }
      };

      if (consId) {
        await FrontendAPI.updateConsultation(consId, submissionData);
      } else {
        const res = await FrontendAPI.createConsultation(submissionData);
        consId = res?.consultation?.id;
        if (consId) setFormData(prev => ({ ...prev, id: consId }));
      }

      addToast('Doctor\'s Note & Prescriptions updated successfully!', 'success');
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
      let consId = formData?.id;
      const submissionData = {
        patientId: patient.id,
        status: 'Finalized',
        finalDiagnosis: formData?.finalDiagnosis || '',
        soap: formData || { subjective: '', objective: '', assessment: '', plan: '' }
      };

      if (consId) {
        await FrontendAPI.updateConsultation(consId, submissionData);
      } else {
        const res = await FrontendAPI.createConsultation(submissionData);
        consId = res?.consultation?.id;
      }

      if (consId) {
        try {
          await FrontendAPI.finalizeConsultation(consId);
        } catch (e) {
          console.log("Finalize endpoint notice:", e);
        }
      }

      // Create Follow-up Appointment if selected
      if (selectedDate) {
        await FrontendAPI.createAppointment({
          patientId: patient.id,
          patientName: patient.name,
          doctorId: currentUser?.uid || 'unknown_doctor',
          doctorName: doctorName,
          date: calculateDate(selectedDate),
          time: '09:00 AM',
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

      // Save unified prescription order
      if (ordersMeds && ordersMeds.length > 0) {
        const formattedMeds = ordersMeds.map(m => ({
          name: m.name,
          genericName: m.name,
          dosage: m.dosage || '',
          frequency: m.frequency || '',
          duration: m.duration || '',
          sig: `${m.dosage || ''} ${m.frequency || ''} for ${m.duration || ''}`.trim()
        }));

        const detailsSummary = ordersMeds.map(m => 
          `${m.name} ${m.dosage || ''} (${m.frequency || ''} for ${m.duration || ''})`.trim()
        ).join('; ');

        await FrontendAPI.createOrder({
          patientId: patient.id,
          patient: patient.name,
          consultationId: consId,
          type: 'Prescription',
          details: detailsSummary,
          medications: formattedMeds,
          priority: 'Routine',
          status: 'pending'
        });
      }

      // Save lab orders
      if (ordersLabs && ordersLabs.length > 0) {
        for (const lab of ordersLabs) {
          await FrontendAPI.createOrder({
            patientId: patient.id,
            patient: patient.name,
            consultationId: consId,
            type: 'Laboratory Request',
            details: lab.name,
            priority: lab.priority || 'Routine',
            status: 'pending'
          });
        }
      }

      addToast('Consultation session successfully finalized & records saved.', 'success');
      navigate('/dashboard');
    } catch (err) {
      console.error(err);
      addToast('Failed to save consultation records.', 'error');
      setIsSubmitting(false);
    }
  };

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
        patientGender={patient?.gender || 'Male'}
        medications={ordersMeds}
        isEditable={true}
        onAddMedication={() => setIsAddMedModalOpen(true)}
        onRemoveMedication={handleRemoveMedication}
        onSaveNote={handleSaveDoctorNote}
        isSaving={isSavingNote}
        showDownloadButton={false}
        signatureUrl={doctorProfile?.signatureUrl || null}
      />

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
            </select>
          </label>
        </div>

        {/* ACTION NAVIGATION BUTTONS */}
        <div className="mt-8 pt-6 border-t border-slate-100 dark:border-slate-700 flex gap-4">
          <button 
            type="button"
            onClick={() => navigate(`/workspace/${patient.id}/orders`)}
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
            <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">
              Medication Name
            </label>
            <input 
              type="text" 
              value={newMedName} 
              onChange={(e) => setNewMedName(e.target.value)} 
              placeholder="e.g. Paracetamol, Amoxicillin" 
              className="w-full bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-primary/20"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">
              Dosage / Strength
            </label>
            <input 
              type="text" 
              value={newMedDosage} 
              onChange={(e) => setNewMedDosage(e.target.value)} 
              placeholder="e.g. 500mg, 10ml" 
              className="w-full bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-primary/20"
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">
                Frequency
              </label>
              <select 
                value={newMedFrequency} 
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
              <label className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">
                Duration
              </label>
              <select 
                value={newMedDuration} 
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
