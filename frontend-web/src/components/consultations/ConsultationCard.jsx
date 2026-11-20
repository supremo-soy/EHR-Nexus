import { useState } from 'react';
import { FileText, Edit, CheckCircle2, XCircle, Building, FileSignature, Microscope, Eye, UploadCloud, Clock } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import { useToast } from '../ui/ToastProvider';
import { useAuth } from '../../context/AuthContext';
import PrescriptionModal from './PrescriptionModal';
import UploadLabModal from '../labs/UploadLabModal';
import { sanitizeHtml } from '../../utils/sanitize';

export default function ConsultationCard({ consultation, orders = [], ordersAreScoped = false }) {
  const { addToast } = useToast();
  const { userRole } = useAuth();
  const [revision, setRevision] = useState(consultation.revision || 0);
  const [addendum, setAddendum] = useState('');
  const [addendumKey, setAddendumKey] = useState(() => crypto.randomUUID());
  const [isEditing, setIsEditing] = useState(false);
  const [soapData, setSoapData] = useState(consultation.soap || { subjective: '', objective: '', assessment: '', plan: '' });
  const [isSaving, setIsSaving] = useState(false);
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [orderUpdates, setOrderUpdates] = useState({});
  const localOrders = orders.map(order => orderUpdates[order.id]?.source === order ? {...order,...orderUpdates[order.id].patch} : order);
  const [selectedLabForUpload, setSelectedLabForUpload] = useState(null);

  const handleLabUploadSuccess = (updatedOrder) => {
    setOrderUpdates(previous => ({...previous,[updatedOrder.id]:{source:orders.find(order=>order.id===updatedOrder.id),patch:updatedOrder}}));
  };

  const patient = consultation.patient || {};
  const dateStr = consultation.date 
    ? new Date(typeof consultation.date === 'string' ? consultation.date : consultation.date._seconds * 1000).toLocaleDateString('en-PH', { timeZone: 'Asia/Manila', year: 'numeric', month: 'short', day: 'numeric' })
    : 'Unknown Date';

  const handleSave = async () => {
    setIsSaving(true);
    try {
      const result = await FrontendAPI.updateConsultation(consultation.id, { soap: soapData, expectedRevision: revision });
      setRevision(result.consultation.revision);
      addToast('Consultation notes updated successfully!', 'success');
      setIsEditing(false);
    } catch (error) {
      addToast(error.message || 'Failed to update consultation notes.', 'error');
    } finally {
      setIsSaving(false);
    }
  };

  const handleCancel = () => {
    setSoapData(consultation.soap || { subjective: '', objective: '', assessment: '', plan: '' });
    setIsEditing(false);
  };

  // The API resolves unique legacy associations. Do not guess in the browser.
  const matchedOrders = ordersAreScoped ? localOrders : localOrders.filter(order => order.consultationId === consultation.id && Boolean(consultation.id));

  const prescriptions = matchedOrders.filter(o => o.type === 'Prescription');
  const labs = matchedOrders.filter(o => o.type === 'Laboratory Request' || o.type === 'Lab' || o.type === 'Lab Test');


  return (
    <div className="bg-white dark:bg-slate-800 rounded-2xl shadow-xs border border-slate-200 dark:border-slate-700 overflow-hidden mb-6">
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

      {consultation.status === 'Finalized' && userRole === 'Doctor' && <div className="p-6 border-b space-y-3">
        <p>Signed note &middot; {consultation.doctorName || 'Signing clinician'}. Signed content is retained.</p>
        {(consultation.addenda || []).map(item => <p key={item.id}>Addendum: {item.text}</p>)}
        <label className="block">Signed addendum<textarea value={addendum} onChange={event => setAddendum(event.target.value)} className="block w-full border rounded-sm p-2" /></label>
        <button disabled={!addendum.trim() || isSaving} onClick={async () => {
          setIsSaving(true);
          try { await FrontendAPI.appendConsultationAddendum(consultation.id, addendum, addendumKey); setAddendum(''); setAddendumKey(crypto.randomUUID()); addToast('Addendum saved. Reload history to view it.', 'success'); }
          catch (error) { addToast(error.message, 'error'); }
          finally { setIsSaving(false); }
        }}>Append signed addendum</button>
      </div>}
      {/* Progress Notes */}
      <div className="p-6 border-b border-slate-200 dark:border-slate-700">
        <div className="flex justify-between items-center mb-4">
          <h4 className="font-bold text-slate-700 dark:text-slate-200">Progress Notes</h4>
          {consultation.status !== 'Finalized' && userRole === 'Doctor' && (!isEditing ? (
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
          ))}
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
                  dangerouslySetInnerHTML={{ __html: sanitizeHtml(soapData[field]) }}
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
        
        {prescriptions.length > 0 ? prescriptions.map(order => (
          <div key={order.id} className="mb-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-700 dark:bg-slate-800">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="text-sm font-semibold text-slate-900 dark:text-slate-100">Prescription · {order.date || dateStr}</p>
                <ul className="mt-2 space-y-1.5">{(order.medications?.length ? order.medications : String(order.details || '').split(/[;\n]/).filter(text => text.trim()).map(text => ({ name: text.trim() }))).map((med, index) => <li key={index} className="text-sm text-slate-700 dark:text-slate-200"><span className="font-semibold">{med.name || med.genericName}</span>{med.dosage ? ' ' + med.dosage : ''}{(med.frequency || med.duration || med.sig) && <span className="block text-xs text-slate-500 dark:text-slate-400">Sig: {med.sig || [med.frequency, med.duration && 'for ' + med.duration].filter(Boolean).join(' ')}</span>}</li>)}</ul>
              </div>
              {order.pdfUrl
                ? <button type="button" onClick={() => FrontendAPI.viewDocument(order.pdfUrl)} className="inline-flex min-h-9 items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700"><FileText size={14} aria-hidden="true" />Open prescription PDF</button>
                : <span className="text-xs text-slate-500 dark:text-slate-400">PDF is being prepared</span>}
            </div>
          </div>
        )) : (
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
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {labs.map((lab, lIdx) => {
                const hasResult = Boolean(lab.resultUrl);
                return (
                  <div key={lIdx} className="p-3 bg-white dark:bg-slate-800/90 border border-purple-100 dark:border-purple-900/40 rounded-xl flex items-center justify-between gap-2 shadow-xs">
                    <div className="overflow-hidden">
                      <div className="flex items-center gap-1.5">
                        <Microscope size={14} className="text-purple-600 shrink-0" />
                        <span className="text-xs font-bold text-slate-800 dark:text-slate-100 truncate">
                          {lab.details || lab.name}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 mt-1">
                        <span className="text-[10px] text-slate-400">
                          {lab.priority || 'Routine'}
                        </span>
                        {hasResult ? (
                          <span className="text-[10px] font-bold text-emerald-600 dark:text-emerald-400 flex items-center gap-0.5">
                            <CheckCircle2 size={10} /> Result Available
                          </span>
                        ) : (
                          <span className="text-[10px] font-bold text-amber-600 dark:text-amber-400 flex items-center gap-0.5">
                            <Clock size={10} /> Awaiting Result
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      {hasResult ? (
                        <button
                          type="button"
                          onClick={() => FrontendAPI.viewDocument(lab.resultUrl)}
                          className="px-2.5 py-1 bg-primary/10 hover:bg-primary text-primary hover:text-white rounded-lg text-xs font-bold flex items-center gap-1 transition-all"
                          title="View uploaded laboratory report"
                        >
                          <Eye size={12} /> View Result
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setSelectedLabForUpload(lab)}
                          className="px-2.5 py-1 bg-purple-50 hover:bg-purple-600 text-purple-700 hover:text-white border border-purple-200 dark:border-purple-800/50 rounded-lg text-xs font-bold flex items-center gap-1 transition-all"
                          title="Attach paper lab result"
                        >
                          <UploadCloud size={12} /> Upload
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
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

      <UploadLabModal
        isOpen={Boolean(selectedLabForUpload)}
        onClose={() => setSelectedLabForUpload(null)}
        order={selectedLabForUpload}
        onSuccess={handleLabUploadSuccess}
        uploaderRole="doctor"
      />
    </div>
  );
}
