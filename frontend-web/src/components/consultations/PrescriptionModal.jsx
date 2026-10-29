import { medicalRecordNumber } from '../../utils/recordPresentation';

import Modal from '../ui/Modal';
import PrescriptionNotePad from './PrescriptionNotePad';
import { historicalPrescriptionProps } from '../../utils/prescriptionHistory';

export default function PrescriptionModal({ isOpen, onClose, consultation, order, patient }) {

  if (!isOpen || !order) return null;

  const meds = order.medications || order.details || [];

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Doctor's Prescription Note" width="max-w-3xl">
      <div className="bg-slate-100 dark:bg-slate-900 p-4 font-sans text-slate-800 dark:text-slate-200">
        <PrescriptionNotePad 
          {...historicalPrescriptionProps(order, consultation)}
          date={order.date || (consultation?.date ? (typeof consultation.date === 'string' ? consultation.date : new Date(consultation.date._seconds * 1000).toLocaleDateString()) : 'Recent')}

          patientMrn={medicalRecordNumber(patient)}
          medications={meds}
          pdfUrl={order.pdfUrl}
          showDownloadButton={true}
        />
      </div>
    </Modal>
  );
}
