import React from 'react';
import Modal from '../ui/Modal';
import { useAuth } from '../../context/AuthContext';
import PrescriptionNotePad from './PrescriptionNotePad';
import { formatClinicalAge } from '../../utils/clinicalFormatters';

export default function PrescriptionModal({ isOpen, onClose, consultation, order, patient }) {
  const { userProfile } = useAuth();

  if (!isOpen || !order) return null;

  const doctorName = order.doctorName || userProfile?.name || 'Dr. Healthcare Provider';
  const license = userProfile?.license || 'N/A';
  const specialty = userProfile?.specialty || 'Internal Medicine';
  
  const meds = order.medications || order.details || [];

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Doctor's Prescription Note" width="max-w-3xl">
      <div className="bg-slate-100 dark:bg-slate-900 p-4 font-sans text-slate-800 dark:text-slate-200">
        <PrescriptionNotePad 
          doctorName={doctorName}
          specialty={specialty}
          licNo={license}
          date={order.date || (consultation?.date ? (typeof consultation.date === 'string' ? consultation.date : new Date(consultation.date._seconds * 1000).toLocaleDateString()) : 'Recent')}
          rxId={order.prescriptionId || order.id || 'RX-Note'}
          patientName={order.patient || patient?.name || 'Patient'}
          patientId={patient?.mrn || 'N/A'}
          patientAge={formatClinicalAge(patient) || patient?.age || '--'}
          patientGender={patient?.gender || '--'}
          medications={meds}
          pdfUrl={order.pdfUrl}
          showDownloadButton={true}
          signatureUrl={order.signatureUrl || userProfile?.signatureUrl || null}
        />
      </div>
    </Modal>
  );
}
