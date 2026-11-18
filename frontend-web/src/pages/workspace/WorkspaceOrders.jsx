import {reportClientFailure} from '../../services/clientDiagnostics';
import { completionPatientUpdate } from '../../utils/clinicalCommands';
import { useState, useEffect } from 'react';
import { useLocation, useNavigate, useOutletContext } from 'react-router-dom';
import { Pill, Microscope, ClipboardCheck, Plus, Trash2, ShieldAlert, BrainCircuit, FileText } from 'lucide-react';
import { useToast } from '../../components/ui/ToastProvider';
import Modal from '../../components/ui/Modal';
import { FrontendAPI } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import PrescriptionNotePad from '../../components/consultations/PrescriptionNotePad';
import { formatClinicalAge, formatDoctorName } from '../../utils/clinicalFormatters';
import { medicalRecordNumber } from '../../utils/recordPresentation';

const AiInsights = ({ patient, formData }) => {
  const [correlations, setCorrelations] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    const fetchInsights = async () => {
      try {
        const history = [];
        const soapData = formData || {};
        const response = await FrontendAPI.correlateDiagnostics(patient, history, soapData);
        let finalCorrelations = [];
        if (response.status === 'accepted' && response.taskId) {
           for (let i = 0; i < 40; i++) {
             await new Promise(r => setTimeout(r, 500));
             if (!isMounted) return;
             const task = await FrontendAPI.getTaskStatus(response.taskId);
             if (task.status === 'SUCCESS') {
               finalCorrelations = task.result || [];
               break;
             }
             if (task.status === 'FAILED') break;
           }
        } else {
          finalCorrelations = response.correlations || [];
        }
        if (isMounted) {
          setCorrelations(finalCorrelations);
          setLoading(false);
        }
      } catch (err) {
        reportClientFailure('WorkspaceOrders',err);
        if (isMounted) setLoading(false);
      }
    };
    fetchInsights();
    return () => { isMounted = false; };
  }, [patient, formData]);

  if (loading) {
    return (
      <div className="mt-8 bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-200 dark:border-slate-700 p-6 flex flex-col items-center justify-center min-h-[150px] gap-3">
        <BrainCircuit className="animate-pulse text-primary" size={32} />
        <span className="text-slate-500 font-bold">Generating AI Insights...</span>
      </div>
    );
  }

  if (correlations.length === 0) {
    return (
      <div className="mt-8 bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-200 dark:border-slate-700 p-6 flex flex-col items-center justify-center min-h-[150px]">
        <span className="text-slate-500 text-sm">Diagnostic ranking unavailable for the current consultation.</span>
      </div>
    );
  }

  return (
    <div className="mt-8 bg-linear-to-r from-primary/5 to-indigo-500/5 rounded-2xl border border-primary/20 p-6">
      <h2 className="text-xl font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2 mb-4">
        <BrainCircuit className="text-primary" size={24} />
        AI Diagnosis / Correlation History
      </h2>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {correlations.map((corr, idx) => (
          <div key={idx} className="bg-white dark:bg-slate-800 p-4 rounded-xl border border-slate-200 dark:border-slate-700/60 shadow-xs text-sm transition-all hover:shadow-md">
            <div className="flex justify-between items-center mb-2">
              <span className="font-bold text-slate-800 dark:text-slate-100 text-base">{corr.condition}</span>
              {corr.source === 'clinician-selection' && <span className="text-xs font-medium text-slate-500 dark:text-slate-400">Clinician selection</span>}
            </div>
            <p className="text-slate-600 dark:text-slate-300 mb-3">{corr.summary}</p>
            {corr.recommendedMeds && corr.recommendedMeds.length > 0 && (
              <div className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                <strong className="flex items-center gap-1 mb-1 text-slate-700 dark:text-slate-200"><Pill size={12}/> Recommended Meds:</strong>
                {corr.recommendedMeds.join(', ')}
              </div>
            )}
            {corr.recommendedLabs && corr.recommendedLabs.length > 0 && (
              <div className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                <strong className="flex items-center gap-1 mb-1 text-slate-700 dark:text-slate-200"><Microscope size={12}/> Suggested tests to confirm:</strong>
                {corr.recommendedLabs.join(', ')}
              </div>
            )}
            {corr.recommendedTests?.some(test => test.status === 'on-file') && (
              <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">Already on file: {corr.recommendedTests.filter(test => test.status === 'on-file').map(test => test.name).join(', ')}</p>
            )}
            {corr.testsNote && <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">{corr.testsNote}</p>}
            {corr.testsSource && <p className="mt-1 text-[11px] text-slate-400">Test suggestions: {corr.testsSource}. The doctor decides what to order.</p>}
            {corr.treatmentReference && <TreatmentReference reference={corr.treatmentReference}/>}
          </div>
        ))}
      </div>
    </div>
  );
};

export default function WorkspaceOrders() {
  const [showAI, setShowAI] = useState(false);
  const { patient, formData, ordersMeds, setOrdersMeds, ordersLabs, setOrdersLabs } = useOutletContext();
  const navigate = useNavigate();
  const location = useLocation();
  const { addToast } = useToast();
  const { userRole, userProfile } = useAuth();
  const isDoctor = userRole === 'Doctor';

  // Modal Open/Close States
  const [isMedModalOpen, setIsMedModalOpen] = useState(false);
  const [isLabModalOpen, setIsLabModalOpen] = useState(false);
  const [isRxPreviewOpen, setIsRxPreviewOpen] = useState(false);
  const [registeredClinics, setRegisteredClinics] = useState([]);
  useEffect(() => {
    if (!isDoctor || !isRxPreviewOpen) return;
    let live = true;
    FrontendAPI.getClinicDetails().then(rows => { if (live) setRegisteredClinics(rows); }).catch(() => { if (live) setRegisteredClinics([]); });
    return () => { live = false; };
  }, [isDoctor, isRxPreviewOpen]);
  const patientClinic = patient.clinicName || patient.clinic || patient.clinicId;
  const prescriptionClinic = patientClinic ? registeredClinics.find(item => item.name === patientClinic || item.id === patientClinic) : registeredClinics.length === 1 ? registeredClinics[0] : null;
  const contextKey = JSON.stringify(completionPatientUpdate(patient, formData));
  const [safetyError, setSafetyError] = useState(null);
  const [allergyConflicts, setAllergyConflicts] = useState([]);

  useEffect(() => {
    let cancelled = false;
    if (!ordersMeds.length) return;
    FrontendAPI.reviewPrescribing(patient.id, ordersMeds, JSON.parse(contextKey))
      .then(res => { if (!cancelled) { setSafetyError(null); setAllergyConflicts(res.conflicts || []); } })
      .catch(error => { if (!cancelled) { setSafetyError(error); setAllergyConflicts([]); } });
    return () => { cancelled = true; };
  }, [ordersMeds, patient.id, contextKey]);

  // Form Field States
  const [medName, setMedName] = useState('');
  const [medDosage, setMedDosage] = useState('');
  const [medFrequency, setMedFrequency] = useState('Once daily');
  const [medDuration, setMedDuration] = useState('30 days');

  const [labName, setLabName] = useState('');
  const [labPriority, setLabPriority] = useState('Routine');

  const handleOpenMedModal = () => {
    setMedName('');
    setMedDosage('');
    setMedFrequency('Once daily');
    setMedDuration('30 days');
    setIsMedModalOpen(true);
  };

  const handleSaveMedication = (e) => {
    e.preventDefault();
    if (!medName.trim() || !medDosage.trim()) {
      addToast('Medication name and dosage / strength are required.', 'error');
      return;
    }
    setOrdersMeds(previous => [...previous, {
      id: crypto.randomUUID(),
      name: medName.trim(),
      dosage: medDosage.trim(),
      frequency: medFrequency,
      duration: medDuration
    }]);
    setIsMedModalOpen(false);
    addToast(`${medName} added to pending orders.`, 'success');
  };

  const handleOpenLabModal = () => {
    setLabName('');
    setLabPriority('Routine');
    setIsLabModalOpen(true);
  };

  const handleSaveLab = (e) => {
    e.preventDefault();
    if (!labName.trim()) {
      addToast('Lab request name is required.', 'error');
      return;
    }
    setOrdersLabs(previous => [...previous, {
      id: crypto.randomUUID(),
      name: labName.trim(),
      priority: labPriority
    }]);
    setIsLabModalOpen(false);
    addToast(`${labName} added to pending lab requests.`, 'success');
  };

  const handleComplete = () => {
    navigate(`/workspace/${patient.id}/summary${location.search}`);
  };

  const removeMed = (id) => setOrdersMeds(previous => previous.filter(m => m.id !== id));
  const removeLab = (id) => setOrdersLabs(previous => previous.filter(l => l.id !== id));

  return (
    <div className="max-w-5xl mx-auto animate-in fade-in slide-in-from-bottom-4 duration-500">
      <div className="flex flex-wrap gap-3 justify-between items-end mb-8">
        <div>
          <h1 className="text-3xl font-bold text-slate-800 dark:text-slate-100 tracking-tight">Rx prescriptions & labs</h1>
          <p className="text-slate-500 dark:text-slate-400 mt-1">Prepare prescriptions and laboratory requests, then review all consultation inputs.</p>
        </div>
        <button
          onClick={handleComplete}
          disabled={!isDoctor}
          title={!isDoctor ? 'A doctor must sign and complete the consultation' : undefined}
          className="flex min-h-11 items-center gap-2 px-6 py-3 bg-blue-600 text-white rounded-xl hover:bg-blue-700 transition-all font-semibold disabled:opacity-50"
        >
          <ClipboardCheck size={20} />
          {isDoctor ? 'Review Summary' : 'Doctor signature required'}
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Medications */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-200 dark:border-slate-700 flex flex-col">
          <div className="p-6 border-b border-slate-100 dark:border-slate-700/60 flex justify-between items-center">
            <h2 className="text-xl font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
              <Pill className="text-primary" size={24} />
              Rx prescriptions
            </h2>
            <button
              onClick={handleOpenMedModal}
              className="text-primary hover:bg-primary/10 p-2 rounded-lg transition-colors flex items-center gap-1 text-sm font-bold"
            >
              <Plus size={16} /> Add New
            </button>
          </div>

          {ordersMeds.length > 0 && allergyConflicts.length > 0 && (
            <div className="mx-6 mt-4 space-y-3">
              {allergyConflicts.map((c, idx) => {
                const isObj = typeof c === 'object' && c !== null;
                const severity = isObj ? c.severity : (c.includes('CRITICAL') ? 'CRITICAL' : 'MODERATE');
                const title = isObj ? c.title : c;
                const description = isObj ? c.description : null;
                const recommendation = isObj ? c.recommendation : null;

                const isCrit = severity === 'CRITICAL';
                return (
                  <div
                    key={idx}
                    className={`p-4 rounded-xl border transition-all ${
                      isCrit
                        ? 'bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-800/50 text-rose-900 dark:text-rose-200'
                        : 'bg-amber-50 dark:bg-amber-950/30 border-amber-200 dark:border-amber-800/50 text-amber-900 dark:text-amber-200'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <h4 className="font-bold flex items-center gap-2 text-sm">
                        <ShieldAlert size={16} className={isCrit ? 'text-rose-600 dark:text-rose-400' : 'text-amber-600 dark:text-amber-400'} />
                        {title}
                      </h4>
                      <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wider ${
                        isCrit
                          ? 'bg-rose-200 dark:bg-rose-900 text-rose-800 dark:text-rose-200'
                          : 'bg-amber-200 dark:bg-amber-900 text-amber-800 dark:text-amber-200'
                      }`}>
                        {severity}
                      </span>
                    </div>
                    {description && <p className="text-xs mt-1 leading-relaxed opacity-90">{description}</p>}
                    {recommendation && (
                      <div className="mt-2 pt-2 border-t border-current/10 text-[11px] font-medium flex items-start gap-1">
                        <strong>Action:</strong> <span>{recommendation}</span>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          <div className="p-6 flex-1">
            <button type="button" onClick={() => setIsRxPreviewOpen(true)} className="mb-4 flex min-h-11 w-full items-center justify-center gap-2 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 font-semibold text-blue-700 hover:bg-blue-100 dark:border-blue-800 dark:bg-blue-950/40 dark:text-blue-200">
              <FileText size={18} aria-hidden="true" /> Preview Rx prescription
            </button>
            {ordersMeds.length === 0 ? (
              <div className="text-center text-slate-400 py-8 italic">No medications ordered.</div>
            ) : (
              <ul className="space-y-4">
                {ordersMeds.map(med => (
                  <li key={med.id} className="flex justify-between items-start p-4 rounded-xl border border-slate-100 dark:border-slate-700/60 bg-slate-50 dark:bg-slate-800/50 group hover:border-primary/30 transition-colors">
                    <div>
                      <h4 className="font-bold text-slate-800 dark:text-slate-100 text-lg">{med.name} <span className="text-slate-500 dark:text-slate-400 text-base font-normal">{med.dosage}</span></h4>
                      <p className="text-sm text-slate-600 dark:text-slate-300 mt-1">Sig: {med.frequency} for {med.duration}</p>
                    </div>
                    <button
                      type="button"
                      aria-label={`Remove prescription ${med.name}`}
                      onClick={() => removeMed(med.id)}
                      className="text-slate-400 hover:text-danger p-2 transition-colors rounded-lg hover:bg-danger/10"
                    >
                      <Trash2 size={18} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Labs */}
        <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-200 dark:border-slate-700 flex flex-col">
          <div className="p-6 border-b border-slate-100 dark:border-slate-700/60 flex justify-between items-center">
            <h2 className="text-xl font-bold text-slate-800 dark:text-slate-100 flex items-center gap-2">
              <Microscope className="text-purple-600" size={24} />
              Laboratory Requests
            </h2>
            <button
              onClick={handleOpenLabModal}
              className="text-purple-600 hover:bg-purple-600/10 p-2 rounded-lg transition-colors flex items-center gap-1 text-sm font-bold"
            >
              <Plus size={16} /> Add New
            </button>
          </div>

          <div className="p-6 flex-1">
            {ordersLabs.length === 0 ? (
              <div className="text-center text-slate-400 py-8 italic">No labs ordered.</div>
            ) : (
              <ul className="space-y-4">
                {ordersLabs.map(lab => (
                  <li key={lab.id} className="flex justify-between items-center p-4 rounded-xl border border-slate-100 dark:border-slate-700/60 bg-slate-50 dark:bg-slate-800/50 group hover:border-purple-300 transition-colors">
                    <div>
                      <h4 className="font-bold text-slate-800 dark:text-slate-100">{lab.name}</h4>
                      <div className="flex gap-2 mt-2">
                        <span className={`px-2 py-0.5 rounded-sm text-xs font-bold ${
                          lab.priority === 'Stat' ? 'bg-danger/10 text-danger' : 'bg-slate-200 text-slate-600 dark:text-slate-300'
                        }`}>
                          {lab.priority}
                        </span>
                      </div>
                    </div>
                    <button
                      type="button"
                      aria-label={`Remove lab request ${lab.name}`}
                      onClick={() => removeLab(lab.id)}
                      className="text-slate-400 hover:text-danger p-2 transition-colors rounded-lg hover:bg-danger/10 opacity-0 group-hover:opacity-100"
                    >
                      <Trash2 size={18} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>

      {ordersMeds.length > 0 && safetyError && <p role="alert" className="p-3 border border-amber-300 rounded-lg">Prescribing check unavailable: {safetyError.message}. A successful prescribing review is required before signing.</p>}
      {isDoctor && <button type="button" aria-expanded={showAI} onClick={() => setShowAI(value => !value)} className="mt-6 px-4 py-2 border rounded-lg">{showAI ? 'Hide optional AI support' : 'Show optional AI support'}</button>}
      {isDoctor && showAI && <AiInsights patient={patient} formData={formData} />}

      {/* Medication Order Modal */}
      <Modal isOpen={isRxPreviewOpen} onClose={() => setIsRxPreviewOpen(false)} title="Rx prescription preview" width="max-w-4xl">
        <div className="bg-slate-100 p-3 sm:p-6 dark:bg-slate-900">
          <PrescriptionNotePad
            isDraft
            clinicName={prescriptionClinic?.name || 'Clinic details not recorded'}
            clinicAddress={prescriptionClinic?.address || ''}
            clinicContact={prescriptionClinic?.contact || ''}
            doctorName={formatDoctorName(userProfile?.name) || 'Doctor name not recorded'}
            specialty={userProfile?.specialty || 'Not recorded'}
            prcNo={userProfile?.prcNumber || 'Not recorded'}
            ptrNo={userProfile?.ptrNumber || 'Not recorded'}
            licNo={userProfile?.license || 'Not recorded'}
            date={new Date().toLocaleDateString('en-US', { timeZone: 'Asia/Manila', month: 'short', day: 'numeric', year: 'numeric' })}
            patientName={patient.name}
            patientMrn={medicalRecordNumber(patient)}
            patientAge={formatClinicalAge(patient)}
            patientGender={patient.gender || 'Not recorded'}
            medications={ordersMeds}
            isEditable={isDoctor}
            onAddMedication={() => { setIsRxPreviewOpen(false); handleOpenMedModal(); }}
            onRemoveMedication={removeMed}
            showDownloadButton={false}
          />
        </div>
      </Modal>
      <Modal isOpen={isMedModalOpen} onClose={() => setIsMedModalOpen(false)} title="Add Prescription Order" width="max-w-md">
        <form onSubmit={handleSaveMedication} className="p-6 space-y-4">
          <div>
            <label htmlFor="WorkspaceOrders-medName" className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">Medication Name</label>
            <input
              type="text"
              value={medName} id="WorkspaceOrders-medName"
              onChange={(e) => setMedName(e.target.value)}
              placeholder="e.g. Amoxicillin, Lisinopril"
              minLength="2" maxLength="120"
              className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-hidden focus:ring-2 focus:ring-primary/20"
              required
            />
          </div>
          <div>
            <label htmlFor="WorkspaceOrders-medDosage" className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">Dosage / Strength</label>
            <input
              type="text"
              value={medDosage} id="WorkspaceOrders-medDosage"
              required
              onChange={(e) => setMedDosage(e.target.value)}
              placeholder="e.g. 500mg, 10ml"
              minLength="1" maxLength="80"
              className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-hidden focus:ring-2 focus:ring-primary/20"
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="WorkspaceOrders-medFrequency" className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">Frequency</label>
              <select
                value={medFrequency} id="WorkspaceOrders-medFrequency"
                onChange={(e) => setMedFrequency(e.target.value)}
                className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl px-3 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-hidden focus:ring-2 focus:ring-primary/20"
              >
                <option value="Once daily">Once daily</option>
                <option value="Twice daily">Twice daily</option>
                <option value="Three times daily">Three times daily</option>
                <option value="Four times daily">Four times daily</option>
                <option value="Every 4 hours">Every 4 hours</option>
                <option value="Every 6 hours">Every 6 hours</option>
                <option value="Every 8 hours">Every 8 hours</option>
                <option value="As needed (PRN)">As needed (PRN)</option>
              </select>
            </div>
            <div>
              <label htmlFor="WorkspaceOrders-medDuration" className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">Duration</label>
              <select
                value={medDuration} id="WorkspaceOrders-medDuration"
                onChange={(e) => setMedDuration(e.target.value)}
                className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl px-3 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-hidden focus:ring-2 focus:ring-primary/20"
              >
                <option value="5 days">5 days</option>
                <option value="7 days">7 days</option>
                <option value="10 days">10 days</option>
                <option value="14 days">14 days</option>
                <option value="30 days">30 days</option>
                <option value="60 days">60 days</option>
                <option value="90 days">90 days</option>
                <option value="Ongoing">Ongoing</option>
              </select>
            </div>
          </div>
          <div className="pt-4 border-t border-slate-100 dark:border-slate-700/60 flex gap-3">
            <button
              type="button"
              onClick={() => setIsMedModalOpen(false)}
              className="w-1/2 py-2.5 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold rounded-xl hover:bg-slate-50 dark:bg-slate-800/50 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="w-1/2 py-2.5 bg-primary text-white font-bold rounded-xl hover:bg-primary/90 transition-colors shadow-md shadow-primary/10"
            >
              Add Order
            </button>
          </div>
        </form>
      </Modal>

      {/* Lab Order Modal */}
      <Modal isOpen={isLabModalOpen} onClose={() => setIsLabModalOpen(false)} title="Order Laboratory Request" width="max-w-md">
        <form onSubmit={handleSaveLab} className="p-6 space-y-4">
          <div>
            <label htmlFor="WorkspaceOrders-labName" className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">Laboratory Test Name</label>
            <input
              type="text"
              value={labName} id="WorkspaceOrders-labName"
              onChange={(e) => setLabName(e.target.value)}
              placeholder="e.g. CBC, Lipid Panel, HbA1c"
              minLength="2" maxLength="160"
              className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl px-4 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-hidden focus:ring-2 focus:ring-primary/20"
              required
            />
          </div>
          <div>
            <label htmlFor="WorkspaceOrders-labPriority" className="block text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-1">Priority</label>
            <select
              value={labPriority} id="WorkspaceOrders-labPriority"
              onChange={(e) => setLabPriority(e.target.value)}
              className="w-full bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl px-3 py-2.5 text-slate-800 dark:text-slate-100 focus:outline-hidden focus:ring-2 focus:ring-primary/20"
            >
              <option value="Routine">Routine</option>
              <option value="Stat">Stat (Urgent)</option>
            </select>
          </div>
          <div className="pt-4 border-t border-slate-100 dark:border-slate-700/60 flex gap-3">
            <button
              type="button"
              onClick={() => setIsLabModalOpen(false)}
              className="w-1/2 py-2.5 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 font-bold rounded-xl hover:bg-slate-50 dark:bg-slate-800/50 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="w-1/2 py-2.5 bg-purple-600 text-white font-bold rounded-xl hover:bg-purple-700 transition-colors shadow-md shadow-purple-600/10"
            >
              Add Order
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}


const SCREEN_STYLE = {
  'no-listed-conflict': ['No listed conflict for this patient', 'text-emerald-700 dark:text-emerald-300'],
  caution: ['Caution', 'text-amber-700 dark:text-amber-300'],
  conflict: ['Conflict for this patient', 'text-red-700 dark:text-red-300'],
};

function TreatmentReference({ reference }) {
  return (
    <details className="mt-3 rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-700" aria-label="Guideline treatment reference">
      <summary className="cursor-pointer font-semibold text-slate-700 dark:text-slate-200">Guideline treatment reference</summary>
      <p className="mt-2 text-slate-500 dark:text-slate-400">Source: {reference.source}</p>
      {reference.note && <p className="mt-1 text-slate-600 dark:text-slate-300">{reference.note}</p>}
      <ul className="mt-2 space-y-2">
        {reference.options.map((option, index) => (
          <li key={index} className={option.line === 'avoid' ? 'text-red-700 dark:text-red-300' : 'text-slate-700 dark:text-slate-200'}>
            <span className="font-semibold">{option.line === 'avoid' ? 'Avoid' : option.line.replace('-', ' ')}:</span> {option.label}
            {option.note && <span className="block text-slate-500 dark:text-slate-400">{option.note}</span>}
            {option.screening?.alternatives?.map((alternative, i) => {
              const [label, tone] = SCREEN_STYLE[alternative.status] || ['Not screened', 'text-slate-500'];
              return <span key={i} className={`block ${tone}`}>{alternative.drug}: {label}{alternative.findings.length > 0 && ` (${alternative.findings.map(item => item.title).join('; ')})`}</span>;
            })}
          </li>
        ))}
      </ul>
      <p className="mt-2 text-[11px] text-slate-400">{reference.disclaimer}</p>
    </details>
  );
}
