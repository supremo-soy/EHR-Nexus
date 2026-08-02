import React, { useState } from 'react';
import { FileText, Edit, CheckCircle2, XCircle, FileSpreadsheet, Building } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../ui/ToastProvider';
import PrescriptionModal from './PrescriptionModal';

export default function ConsultationCard({ consultation, orders = [] }) {
  const { addToast } = useToast();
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

  // Find related orders (e.g. on same day or matching consultation ID)
  // For now, assume orders passed are filtered for this patient/consultation
  const prescriptions = orders.filter(o => o.type === 'Prescription');
  const labs = orders.filter(o => o.type !== 'Prescription');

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
              className="text-sm flex items-center gap-1 px-3 py-1.5 bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 rounded-md transition-colors"
            >
              <Edit size={14} /> Edit
            </button>
          ) : (
            <div className="flex gap-2">
              <button 
                onClick={handleCancel}
                className="text-sm flex items-center gap-1 px-3 py-1.5 bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 rounded-md transition-colors"
              >
                <XCircle size={14} /> Cancel
              </button>
              <button 
                onClick={handleSave}
                disabled={isSaving}
                className="text-sm flex items-center gap-1 px-3 py-1.5 bg-primary hover:bg-primary/90 text-white rounded-md transition-colors disabled:opacity-50"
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

      {/* Issued Medical Documents */}
      <div className="p-6 border-b border-slate-200 dark:border-slate-700">
        <h4 className="font-bold text-slate-700 dark:text-slate-200 mb-4">Issued Medical Documents</h4>
        
        <div className="flex gap-4 flex-wrap">
          {prescriptions.map(rx => (
            <div 
              key={rx.id} 
              onClick={() => setSelectedOrder(rx)}
              className="flex flex-col items-center justify-center p-4 border border-slate-200 dark:border-slate-700 rounded-xl hover:bg-slate-50 dark:hover:bg-slate-700 cursor-pointer transition-colors w-32 h-32"
            >
              <div className="w-12 h-12 bg-success/10 text-success rounded-full flex items-center justify-center mb-2">
                <FileText size={24} />
              </div>
              <span className="text-xs font-bold text-center">Prescription</span>
            </div>
          ))}
          
          {labs.map(lab => (
            <div 
              key={lab.id} 
              className="flex flex-col items-center justify-center p-4 border border-slate-200 dark:border-slate-700 rounded-xl hover:bg-slate-50 dark:hover:bg-slate-700 cursor-pointer transition-colors w-32 h-32"
            >
              <div className="w-12 h-12 bg-secondary/10 text-secondary rounded-full flex items-center justify-center mb-2">
                <FileSpreadsheet size={24} />
              </div>
              <span className="text-xs font-bold text-center">{lab.type}</span>
            </div>
          ))}

          {prescriptions.length === 0 && labs.length === 0 && (
            <p className="text-sm text-slate-500 italic">No medical documents issued.</p>
          )}
        </div>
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
