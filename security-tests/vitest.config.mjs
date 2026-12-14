import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vitest/config';

const config = defineConfig({
  resolve: { alias: { 'firebase/app': fileURLToPath(new URL('../frontend-web/node_modules/firebase/app/dist/index.mjs', import.meta.url)), 'dompurify': fileURLToPath(new URL('../frontend-web/node_modules/dompurify/dist/purify.es.mjs', import.meta.url)), 'firebase/firestore': fileURLToPath(new URL('../frontend-web/node_modules/firebase/firestore/dist/index.mjs', import.meta.url)), 'firebase/auth': fileURLToPath(new URL('../frontend-web/node_modules/firebase/auth/dist/index.mjs', import.meta.url)), 'react-router-dom': fileURLToPath(new URL('../frontend-web/node_modules/react-router-dom/dist/index.mjs', import.meta.url)) } },
  test: { environment: 'jsdom', testTimeout: 15000, include: ['patientInvitations.test.mjs', 'applicationSessions.test.mjs', 'safeErrors.test.mjs', 'uploadSecurity.test.mjs', 'secretaryActivationService.test.mjs', 'secretaryInvitations.test.mjs', 'phase7Operations.test.mjs', 'phase5Security.test.mjs', 'phase5Sanitizer.test.mjs', 'phase4Enhancements.test.mjs', 'adminPortal.test.mjs', 'portalRoles.test.mjs', 'workspaceFlow.test.mjs', 'workspaceSummary.test.mjs', 'paymentOperations.test.mjs', 'appointmentCheckout.test.mjs', 'patientAppointmentRequest.test.mjs', 'patientRegistration.test.mjs', 'doctorScheduling.test.mjs', 'scheduleAppointmentModal.test.mjs', 'consultationQueue.test.mjs', 'clinicalOrders.test.mjs', 'newClinicalOrder.test.mjs', 'clinicalDraft.test.mjs', 'draftApiIdentity.test.mjs', 'encounterCompletion.test.mjs', 'phase3Clinical.test.mjs', 'phase4Api.test.mjs', 'phase4UI.test.mjs', 'phase4Session.test.mjs', 'patientAppointments.test.mjs', 'secretaryAppointments.test.mjs', 'visitIntake.test.mjs', 'newAppointmentModal.test.mjs', 'patientDirectory.test.mjs', 'doctorDirectory.test.mjs', 'medicalRecordDrawer.test.mjs', 'secretaryDashboard.test.mjs', 'secretaryDocuments.test.mjs', 'secretaryProfile.test.mjs', 'doctorProfile.test.mjs', 'clinicalOverview.test.mjs', 'signaturePad.test.mjs', 'patientProfile.test.mjs', 'patientDashboard.test.mjs', 'patientDiagnoses.test.mjs', 'patientMedications.test.mjs', 'patientOrders.test.mjs', 'patientDocuments.test.mjs', 'patientHistory.test.mjs', 'diagnosticSupport.test.mjs', 'loginFlow.test.mjs', 'labOcr.test.mjs', 'ocrReading.test.mjs', 'labReview.test.mjs', 'laboratoryQueue.test.mjs', 'doctorLabReview.test.mjs', 'photoQuality.test.mjs', 'consultationHistory.test.mjs', 'feedbackReview.test.mjs', 'pageRecovery.test.mjs', 'recordPresentation.test.mjs', 'recordRequests.test.mjs', 'requestNotifications.test.mjs', 'documentNotificationLinks.test.mjs', 'notificationCenter.test.mjs', 'theme.test.mjs', 'settings.test.mjs', 'documentViewing.test.mjs'] },
});
config.test.include.push('screenTimeout.test.mjs');
config.test.include.push('androidWorkspace.test.mjs');
config.test.include.push('androidDiagnostics.test.mjs');
config.test.include.push('androidPatientBooking.test.mjs');
config.test.include.push('androidPatientRecords.test.mjs');
config.test.include.push('androidClinicManagement.test.mjs');
config.test.include.push('androidAppPdfPreview.test.mjs');
config.test.include.push('prescriberReadiness.test.mjs');
config.test.include.push('sourceRecords.test.mjs');
config.test.include.push('steadyHeight.test.mjs');
config.test.include.push('bloodTypeAtSigning.test.mjs');
config.test.include.push('passwordRules.test.mjs');
config.test.include.push('setupChecklist.test.mjs');
config.test.include.push('aiNotice.test.mjs');
config.test.include.push('documentBatch.test.mjs');
config.test.include.push('clinicAdmin.test.mjs', 'userActivity.test.mjs', 'viewCache.test.mjs', 'continueButton.test.mjs');
export default config;
