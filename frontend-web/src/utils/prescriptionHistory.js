import { formatClinicalAge } from './clinicalFormatters';

// Use the API-authorized live signature for preview only. Other details stay frozen.
export function historicalPrescriptionProps(order, consultation = {}) {
  const frozen = order.prescriptionSnapshot || {};
  const doctor = frozen.doctor || {}, patient = frozen.patient || {}, clinic = frozen.clinic || {};
  const age = patient.age ?? consultation.encounterAge;
  return {
    doctorName: doctor.name || order.doctorName || consultation.doctorName || 'Doctor not recorded',
    specialty: doctor.specialty || 'Not recorded',
    prcNo: doctor.prcNumber || 'Not recorded', ptrNo: doctor.ptrNumber || 'Not recorded', licNo: doctor.license || 'Not recorded',
    signatureUrl: order.previewSignatureUrl || doctor.signatureUrl || order.signatureUrl || null,
    signatureNotice: order.previewSignatureUrl
      ? 'Current profile signature shown in preview. The issued PDF keeps its original signature.'
      : doctor.signatureUrl ? 'Signature saved when this prescription was signed.' : '',
    clinicName: clinic.name || 'Clinic details not recorded', clinicAddress: clinic.address || '', clinicContact: clinic.contact || '',
    patientName: patient.name || order.patient || consultation.patient?.name || 'Patient name not recorded',
    patientAge: age !== undefined && age !== null ? formatClinicalAge(age) : 'Age not recorded at visit',
    patientGender: patient.gender || consultation.clinicalSnapshot?.gender || 'Not recorded',
  };
}
