import React, { useState } from 'react';
import { FileText, Edit, CheckCircle2, XCircle, FileSpreadsheet, Building, FileSignature, Download, Pill, Microscope } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../ui/ToastProvider';
import { useAuth } from '../../context/AuthContext';
import PrescriptionModal from './PrescriptionModal';
import PrescriptionNotePad from './PrescriptionNotePad';

export default function ConsultationCard({ consultation, orders = [] }) {
  const { addToast } = useToast();
  const { userProfile } = useAuth();
  const [isEditing, setIsEditing] = useState(false);
  const [soapData, setSoapData] = useState(consultation.soap || { subjective: '', objective: '', assessment: '', plan: '' });
  const [isSaving, setIsSaving] = useState(false);
  const [selectedOrder, setSelectedOrder] = useState(null);

  const patient = consultation.patient || {};
  const dateStr = consultation.date 
    ? (typeof consultation.date === 'string' ? consultation.date : new Date(consultation.date._seconds * 1000).toLocaleDateString())
    : 'Unknown Date';

  const handleSave = async () => {
    setIsSaving(true);
    try {
      await FrontendAPI.updateConsultation(consultation.id, { soap: soapData });
      addToast('Consultation updated successfully', 'success');
      setIsEditing(false);
    } catch (error) {
      addToast('Failed to update consultation', 'error');
    }
    setIsSaving(false);
  };

  const handleCancel = () => {
    setSoapData(consultation.soap || { subjective: '', objective: '', assessment: '', plan: '' });
    setIsEditing(false);
  };

  // Find related orders using STRICT consultationId matching.
  // Only fall back to patient+date matching if the order has no consultationId at all.
  const matchedOrders = orders.filter(o => {
    if (o.consultationId && consultation.id) {
      return o.consultationId === consultation.id;
    }
    // Legacy fallback for orders with no consultationId: match by patient AND date
    if (!o.consultationId) {
      const patientMatch = o.patientId && (o.patientId === consultation.patientId || o.patientId === consultation.patient?.id);
      const dateMatch = o.date === dateStr || o.date === consultation.date;
      return patientMatch && dateMatch;
    }
    return false;
  });

  const prescriptions = matchedOrders.filter(o => o.type === 'Prescription');
  const labs = matchedOrders.filter(o => o.type === 'Laboratory Request' || o.type === 'Lab' || o.type === 'Lab Test');

  // Collect all medications across prescriptions for this consultation
  const allConsultationMeds = [];
  prescriptions.forEach(p => {
    if (p.medications && p.medications.length > 0) {
      allConsultationMeds.push(...p.medications);
    } else if (p.details) {
      const items = p.details.split(/;|\n/).map(s => s.trim()).filter(Boolean);
      items.forEach(item => {
        allConsultationMeds.push({ name: item, dosage: '', frequency: '', duration: '', sig: item });
      });
    }
  });

  const pdfOrder = prescriptions.find(p => p.pdfUrl) || prescriptions[0];

  return (
    <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-sm border border-slate-200 dark:border-slate-700 overflow-hidden mb-6">
      {/* Header */}
      <div className="p-4 bg-slate-50 dark:bg-slate-800/80 border-b border-slate-200 dark:border-slate-700 flex justify-between items-start">
        <div>
          <h3 className="font-bold flex items-center gap-2 text-slate-800 dark:text-slate-100">
            <FileText size={18} className="text-primary" />
            Consultation {patient?.name ? `- ${patient.name}` : ''}
          </h3>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">{dateStr}</p>
          <p className="text-sm text-slate-500 dark:text-slate-400 flex items-center gap-1 mt-1">
            <Building size={14} /> EHR Nexus Clinic / Hospital
          </p>
        </div>
      </div>

      {/* Progress Notes */}
      <div className="p-6 border-b border-slate-200 dark:border-slate-700">
        <div className="flex justify-between items-center mb-4">
          <h4 className="font-bold text-slate-700 dark:text-slate-200">Progress Notes</h4>
          {!isEditing ? (
            <button 
              onClick={() => setIsEditing(true)}
              className="text-sm flex items-center gap-1 px-3 py-1.5 bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 rounded-md transition-colors font-bold"
            >
              <Edit size={14} /> Edit
            </button>
          ) : (
            <div className="flex gap-2">
              <button 
                onClick={handleCancel}
                className="text-sm flex items-center gap-1 px-3 py-1.5 bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 rounded-md transition-colors font-bold"
              >
                <XCircle size={14} /> Cancel
              </button>
              <button 
                onClick={handleSave}
                disabled={isSaving}
                className="text-sm flex items-center gap-1 px-3 py-1.5 bg-primary hover:bg-primary/90 text-white rounded-md transition-colors disabled:opacity-50 font-bold"
              >
                <CheckCircle2 size={14} /> {isSaving ? 'Saving...' : 'Save'}
              </button>
            </div>
          )}
        </div>

        <div className="space-y-4">
          {['subjective', 'objective', 'assessment', 'plan'].map((field) => (
            <div key={field}>
              <h5 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">{field}</h5>
              {isEditing ? (
                <textarea
                  value={soapData[field]}
                  onChange={(e) => setSoapData({ ...soapData, [field]: e.target.value })}
                  className="w-full p-3 rounded-lg border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-700 text-slate-800 dark:text-slate-100 min-h-[80px]"
                />
              ) : soapData[field] ? (
                <div 
                  className="text-sm text-slate-700 dark:text-slate-300 whitespace-pre-wrap leading-relaxed prose dark:prose-invert max-w-none"
                  dangerouslySetInnerHTML={{ __html: soapData[field] }}
                />
              ) : (
                <p className="text-sm text-slate-700 dark:text-slate-300"><span className="italic text-slate-400">None</span></p>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Issued Medical Documents & Prescription Note */}
      <div className="p-6 border-b border-slate-200 dark:border-slate-700 bg-slate-50/50 dark:bg-slate-900/40">
        <h4 className="font-bold text-slate-800 dark:text-slate-100 mb-4 flex items-center gap-2">
          <FileSignature className="text-primary" size={18} />
          Issued Medical Documents & Prescriptions
        </h4>
        
        {allConsultationMeds.length > 0 ? (
          <PrescriptionNotePad 
            doctorName={pdfOrder?.doctorName || consultation.doctorName || 'Dr. Healthcare Provider'}
            specialty="Internal Medicine"
            date={pdfOrder?.date || dateStr}
            rxId={pdfOrder?.prescriptionId || (consultation.id ? `RX-${consultation.id.substring(0, 10).toUpperCase()}` : `RX-${Math.floor(1000000000 + Math.random() * 9000000000)}`)}
            patientName={patient?.name || pdfOrder?.patient || 'Patient'}
            patientId={patient?.id || pdfOrder?.patientId || 'N/A'}
            patientAge={patient?.age || '--'}
            patientGender={patient?.gender || '--'}
            medications={allConsultationMeds}
            pdfUrl={pdfOrder?.pdfUrl}
            showDownloadButton={true}
            signatureUrl={pdfOrder?.signatureUrl || userProfile?.signatureUrl || null}
          />
        ) : (
          <div className="p-6 text-center text-slate-400 italic bg-white dark:bg-slate-800/50 rounded-xl border border-slate-200 dark:border-slate-700 text-sm">
            No medical documents or prescriptions issued for this consultation.
          </div>
        )}

        {/* Laboratory Requests */}
        {labs.length > 0 && (
          <div className="mt-4 pt-4 border-t border-slate-100 dark:border-slate-700">
            <h5 className="text-xs font-bold uppercase tracking-wider text-purple-600 dark:text-purple-400 mb-2 flex items-center gap-1">
              <Microscope size={14} /> Laboratory Requests ({labs.length})
            </h5>
            <div className="flex flex-wrap gap-2">
              {labs.map((lab, lIdx) => (
                <span key={lIdx} className="px-3 py-1 bg-purple-50 text-purple-900 dark:bg-purple-950/40 dark:text-purple-300 border border-purple-200 dark:border-purple-800/40 rounded-lg text-xs font-bold flex items-center gap-1.5">
                  <Microscope size={13} />
                  {lab.details || lab.name} ({lab.priority || 'Routine'})
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      <PrescriptionModal 
        isOpen={!!selectedOrder} 
        onClose={() => setSelectedOrder(null)} 
        order={selectedOrder}
        patient={patient}
      />
    </div>
  );
}
