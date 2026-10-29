
import { Plus, Trash2, Download, Save } from 'lucide-react';
import { FrontendAPI } from '../../services/api';
import BrandLogo from '../ui/BrandLogo';

export default function PrescriptionNotePad({
  doctorName = 'Doctor not recorded',
  specialty = 'Not recorded',
  prcNo = 'N/A',
  ptrNo = 'N/A',
  licNo = 'N/A',
  date = new Date().toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }),
  patientName = 'Patient Name',
  patientMrn = '',
  patientAge = '--',
  patientGender = '--',
  medications = [],
  isEditable = false,
  onAddMedication,
  onRemoveMedication,
  onSaveNote,
  isSaving = false,
  pdfUrl = null,
  showDownloadButton = true,
  signatureUrl = null,
  isDraft = false,
  clinicName = 'Clinic details not recorded',
  clinicAddress = '',
  clinicContact = ''
}) {
  // Parse medications if passed as array or string details
  let medList = [];
  if (Array.isArray(medications) && medications.length > 0) {
    medList = medications;
  } else if (typeof medications === 'string' && medications.trim() !== '') {
    medList = medications.split(/;|\n/).map(s => {
      const trimmed = s.trim();
      return { name: trimmed, sig: trimmed };
    }).filter(m => m.name !== '');
  }

  return (
    <div className="bg-white text-slate-900 rounded-2xl shadow-lg border border-slate-300 p-8 sm:p-10 max-w-3xl mx-auto font-sans relative">

      {isDraft && <p className="mb-6 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm font-semibold text-amber-900">Unsigned draft · Review and sign the consultation to issue this prescription.</p>}

      {/* Top Header Bar for Edit/Save/Download Controls if applicable */}
      {(isEditable || (showDownloadButton && pdfUrl)) && (
        <div className="flex justify-end items-center gap-2 mb-6 pb-4 border-b border-slate-200 print:hidden">
          {isEditable && (
            <>
              {onAddMedication && (
                <button
                  type="button"
                  onClick={onAddMedication}
                  className="flex items-center gap-1.5 px-3 py-1.5 bg-blue-50 text-blue-700 hover:bg-blue-100 rounded-lg text-xs font-bold transition-colors border border-blue-200"
                >
                  <Plus size={14} /> Add Medicine
                </button>
              )}
              {onSaveNote && (
                <button
                  type="button"
                  onClick={onSaveNote}
                  disabled={isSaving}
                  className="flex items-center gap-1.5 px-4 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-bold transition-colors shadow-xs"
                >
                  <Save size={14} /> {isSaving ? 'Saving...' : 'Save / Update Note'}
                </button>
              )}
            </>
          )}

          {!isDraft && showDownloadButton && pdfUrl && (
            <button
              type="button"
              onClick={() => FrontendAPI.viewDocument(pdfUrl)}
              className="flex items-center gap-1.5 px-3.5 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-bold transition-colors shadow-xs"
            >
              <Download size={14} /> Download Rx PDF
            </button>
          )}
        </div>
      )}

      {/* Hospital Letterhead Header */}
      <div className="text-center space-y-1 mb-8">
        <BrandLogo className="mx-auto w-60" />
        <h2 className="text-2xl font-extrabold text-slate-900 tracking-tight">{clinicName}</h2>
        {clinicAddress && <p className="text-sm font-medium text-slate-700">{clinicAddress}</p>}
        {clinicContact && <p className="text-sm font-medium text-slate-700">Contact: {clinicContact}</p>}
      </div>

      {/* Doctor & Prescription Details Grid */}
      <div className="grid grid-cols-2 gap-4 text-sm font-semibold text-slate-800 mb-6">
        <div className="space-y-1">
          <p><strong>Doctor:</strong> {doctorName}</p>
          <p><strong>Specialty:</strong> {specialty}</p>
          <p><strong>PRC No:</strong> {prcNo}</p>
          <p><strong>PTR No:</strong> {ptrNo}</p>
        </div>
        <div className="space-y-1 text-right sm:text-left sm:pl-8">
          <p><strong>Date:</strong> {date}</p>

        </div>
      </div>

      {/* Horizontal Divider */}
      <hr className="border-t-2 border-slate-800 mb-6" />

      {/* Patient Details Grid */}
      <div className="grid grid-cols-2 gap-4 text-sm font-semibold text-slate-800 mb-8">
        <div className="space-y-1">
          <p><strong>Patient Name:</strong> {patientName}</p>
          <p><strong>Age:</strong> {patientAge}</p>
        </div>
        <div className="space-y-1 text-right sm:text-left sm:pl-8">
          {patientMrn && <p><strong>MRN:</strong> {patientMrn}</p>}
          <p><strong>Sex:</strong> {patientGender}</p>
        </div>
      </div>

      {/* Rx Symbol & Medication List */}
      <div className="min-h-[220px] mb-8 relative">
        <div className="font-serif italic font-bold text-4xl text-slate-900 tracking-tighter mb-6">
          Rx
        </div>

        {medList.length === 0 ? (
          <div className="p-6 text-center text-slate-400 italic text-sm border border-dashed border-slate-300 rounded-xl">
            No medications prescribed yet.
          </div>
        ) : (
          <div className="space-y-4 pl-2">
            {medList.map((med, idx) => (
              <div key={med.id || idx} className="flex justify-between items-start group p-2 hover:bg-slate-50 rounded-lg transition-colors border border-transparent hover:border-slate-200">
                <div>
                  <h4 className="font-bold text-slate-900 text-base">
                    {med.name || med.genericName} {med.dosage && <span className="font-semibold text-slate-800">{med.dosage}</span>}
                  </h4>
                  {(med.frequency || med.duration || med.sig) && (
                    <p className="text-xs font-medium text-slate-700 mt-0.5">
                      Sig: {med.sig || `${med.frequency || ''} for ${med.duration || ''}`.trim()}
                    </p>
                  )}
                </div>

                {isEditable && onRemoveMedication && (
                  <button 
                    type="button"
                    aria-label={`Remove prescription ${med.name || med.genericName}`}
                    onClick={() => onRemoveMedication(med.id || idx)}
                    className="text-slate-400 hover:text-red-600 p-1 rounded-sm transition-colors"
                    title="Remove item"
                  >
                    <Trash2 size={16} />
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Doctor Signature Block (Bottom Right) */}
      <div className="flex justify-end mt-12 pt-6">
        <div className="text-center w-64 space-y-1">
          {!isDraft && signatureUrl && (
            <div className="flex justify-center -mb-2">
              <img
                key={signatureUrl}
                src={signatureUrl.startsWith('data:') || signatureUrl.startsWith('http') ? signatureUrl : `${(import.meta.env.VITE_API_URL || 'http://localhost:5000').replace(/\/api\/v1\/?$/, '')}${signatureUrl.startsWith('/') ? '' : '/'}${signatureUrl}`}
                alt="Doctor signature"
                className="h-14 max-w-[200px] object-contain pointer-events-none"
                onLoad={(e) => { e.target.style.display = 'block'; }}
                onError={(e) => { e.target.style.display = 'none'; }}
              />
            </div>
          )}
          <div className="border-b-2 border-slate-800 w-full mb-1" />
          <p className="font-bold text-sm text-slate-900">{doctorName}</p>
          <p className="text-xs text-slate-600 font-medium">Lic No: {licNo}</p>
        </div>
      </div>
    </div>
  );
}
