import React from 'react';
import Modal from '../ui/Modal';
import { Download, QrCode } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export default function PrescriptionModal({ isOpen, onClose, consultation, order, patient }) {
  const { userProfile } = useAuth();

  if (!isOpen || !order) return null;

  // Attempt to parse prescription details from the order's details field
  const parseRxDetails = (details) => {
    // If details are stored as newline-separated or simple text, just return as array of lines
    return details.split('\n').filter(line => line.trim() !== '');
  };

  const rxLines = parseRxDetails(order.details || '');
  const doctorName = order.doctorName || userProfile?.name || 'Unknown Doctor';
  const license = userProfile?.license || 'N/A';
  const specialty = userProfile?.specialty || 'General Practice';
  
  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Prescription Document" width="max-w-2xl">
      <div className="bg-slate-100 dark:bg-slate-900 p-4 font-sans text-slate-800 dark:text-slate-200">
        
        {/* Formal Prescription Document Body */}
        <div className="border border-slate-200 dark:border-slate-700 p-8 rounded-lg relative overflow-hidden bg-white shadow-sm mx-auto max-w-xl" id="prescription-document">
          {/* Watermark (optional conceptual design) */}
          <div className="absolute inset-0 flex items-center justify-center opacity-5 pointer-events-none select-none">
            <div className="transform -rotate-45 text-4xl font-bold text-slate-400 tracking-widest whitespace-nowrap overflow-hidden">
              {Array(10).fill(' EHR NEXUS ').join('')}
            </div>
          </div>

          <div className="relative z-10 text-slate-900">
            {/* Top Section */}
            <div className="text-center mb-6">
              <div className="flex justify-center mb-2">
                <QrCode size={48} className="text-slate-800" />
              </div>
              <p className="text-xs text-slate-500 mb-4">Prescription ID: {order.id}</p>
              
              <h2 className="text-xl font-bold">{doctorName}, MD</h2>
              <p className="text-sm">{specialty}</p>
              <p className="text-sm font-medium mt-1">EHR Nexus Clinic / Hospital</p>
              <p className="text-xs mt-1">License No.: {license}</p>
            </div>

            <hr className="my-6 border-slate-300" />

            {/* Patient Info */}
            <div className="flex justify-between items-end mb-8">
              <div>
                <p className="font-semibold text-slate-900">Patient: <span className="font-bold">{order.patient || patient?.name}</span></p>
                <p className="text-sm text-slate-600">Age: {patient?.age || '--'} years old</p>
                {patient?.gender && <p className="text-sm text-slate-600">Gender: {patient.gender}</p>}
              </div>
              <div className="text-right">
                <p className="text-sm text-slate-600">Prescribed on: <strong className="text-slate-900">{order.date}</strong></p>
              </div>
            </div>

            {/* Rx Body */}
            <div className="mb-12 min-h-[200px]">
              <div className="text-4xl font-serif font-bold italic mb-6 text-slate-900">Rx</div>
              
              {rxLines.length > 0 ? (
                <div className="space-y-4 pl-4">
                  {rxLines.map((line, idx) => {
                    const isMedicineName = !line.toLowerCase().startsWith('sig') && !line.toLowerCase().includes('take');
                    return (
                      <p key={idx} className={`${isMedicineName ? 'font-bold text-base text-slate-900' : 'text-sm text-slate-700 pl-4'} leading-relaxed`}>
                        {line}
                      </p>
                    );
                  })}
                </div>
              ) : (
                <p className="text-slate-400 italic">No medication details specified.</p>
              )}
            </div>

            {/* Signature Area */}
            <div className="flex justify-end mb-8">
              <div className="text-center">
                <div className="w-48 border-b border-slate-400 mb-2 h-12 flex items-end justify-center relative overflow-hidden">
                  <span className="font-serif italic text-2xl text-slate-700 block -mb-1 transform -rotate-2">{doctorName}</span>
                </div>
                <p className="text-sm text-slate-800">Physician's Signature</p>
              </div>
            </div>

            {/* Footer */}
            <div className="text-center">
              <p className="text-xs italic text-slate-500 mb-4">(End of Prescription)</p>
              <p className="text-[10px] text-slate-400 text-justify leading-relaxed">
                Note to User: The information contained in this electronic prescription are those of the prescriber. 
                If any information is changed either manually or electronically, this automatically voids this prescription 
                and drugstores are advised not to serve the contents thereof. The prescriber and creator of the EHR Nexus 
                will not be liable for any loss or damage whatsoever arising from the use of this document.
              </p>
            </div>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex gap-4 mt-6 max-w-xl mx-auto">
          <button className="flex-1 py-3 bg-success hover:bg-success/90 text-white font-bold rounded-lg transition-colors uppercase tracking-wider text-sm shadow-sm">
            Resend Prescription
          </button>
          <button className="flex-1 py-3 bg-white hover:bg-slate-50 text-success border-2 border-success font-bold rounded-lg transition-colors uppercase tracking-wider text-sm shadow-sm">
            Represcribe
          </button>
        </div>

      </div>
    </Modal>
  );
}
