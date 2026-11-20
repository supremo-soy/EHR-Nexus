import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import React, { act } from '../frontend-web/node_modules/react/index.js';
import { createRoot } from '../frontend-web/node_modules/react-dom/client.js';
import SecretaryPatients from '../frontend-web/src/pages/secretary/SecretaryPatients.jsx';
import SecretaryRequests from '../frontend-web/src/pages/secretary/SecretaryRequests.jsx';
import AuditLogs from '../frontend-web/src/pages/admin/AuditLogs.jsx';
import ConsultationCard from '../frontend-web/src/components/consultations/ConsultationCard.jsx';
import {historicalPrescriptionProps} from '../frontend-web/src/utils/prescriptionHistory.js';
import PrescriptionNotePad from '../frontend-web/src/components/consultations/PrescriptionNotePad.jsx';
import { medicalRecordNumber, auditPresentation } from '../frontend-web/src/utils/recordPresentation.js';
const mocks = vi.hoisted(() => ({ patients: vi.fn(), update: vi.fn(), requests: vi.fn(), logs: vi.fn(), users: vi.fn(), exportLogs:vi.fn(), toast: vi.fn() }));
vi.mock('../frontend-web/src/services/api', () => ({ FrontendAPI: { getPatients: mocks.patients, updatePatient: mocks.update, getRequests: mocks.requests, adminGetAuditLogs: mocks.logs, adminGetUsers: mocks.users, adminExportAuditLogs:mocks.exportLogs } }));
vi.mock('../frontend-web/src/context/AuthContext', () => ({useAuth:()=>({currentUser:{uid:'synthetic-staff'}})}));
vi.mock('../frontend-web/src/components/ui/ToastProvider', () => ({ useToast: () => ({ addToast: mocks.toast }) }));
const uid = 'sAJteNsRp0ZHRWcagdBqw0TRJri2';
let host, root;
beforeEach(() => {
  globalThis.React = React; globalThis.IS_REACT_ACT_ENVIRONMENT = true; vi.clearAllMocks();
  mocks.patients.mockImplementation(async params=>{const patients=[{ id: uid, name: 'Synthetic Patient', dob: '1980-01-01', status: 'Active' }];return params?.paginate?{patients,hasMore:false,nextCursor:null}:patients;});
  mocks.update.mockResolvedValue({}); mocks.requests.mockResolvedValue([{ id: uid, patient: 'Synthetic Patient', type: 'Medical certificate', date: '2026-10-13', status: 'Pending' }]);
  mocks.logs.mockResolvedValue([{ id: 'log-key', actorId: uid, action: 'READ_PATIENT', resource: `patients/${uid}`, details: { patientId: uid, nested: { path: uid }, revision: 2 } }]);
  mocks.users.mockResolvedValue([{ id: uid, name: 'Synthetic Clinician' }]);
  mocks.exportLogs.mockResolvedValue({csv:'"Account","Resource"\r\n"Synthetic Clinician","Patient record"',count:1});
  host = document.createElement('div'); document.body.append(host); root = createRoot(host);
});
afterEach(async () => { await act(async () => root.unmount()); host.remove(); vi.restoreAllMocks(); });
const render = (Component, props = {}) => act(async () => root.render(React.createElement(Component, props)));
test('MRN never falls back to the UID or a database key copied into the MRN field', () => {
  expect(medicalRecordNumber({ id: uid })).toBe('');
  expect(medicalRecordNumber({ id: uid, mrn: uid })).toBe('');
  expect(medicalRecordNumber({ id: 'legacy-key', mrn: 'legacy-key' })).toBe('');
  expect(medicalRecordNumber({ id: uid, mrn: 'MRN-2026-0042' })).toBe('MRN-2026-0042');
});
test('patient table and edit modal hide keys while updates keep the exact internal identity', async () => {
  await render(SecretaryPatients);
  expect(host.textContent).toContain('Synthetic Patient'); expect(host.textContent).not.toContain(uid);
  await act(async () => host.querySelector('[title="Edit Patient"]').click());
  expect(document.querySelector('[role="dialog"]').textContent).not.toContain(uid);
  await act(async () => document.querySelector('form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })));
  expect(mocks.update).toHaveBeenCalledWith(uid, expect.objectContaining({ name: 'Synthetic Patient' }));
  expect(mocks.toast.mock.calls.flat().join(' ')).not.toContain(uid);
});
test('request table and processing dialog use human labels', async () => {
  await render(SecretaryRequests);
  expect(host.textContent).toContain('Medical certificate'); expect(host.textContent).not.toContain(uid);
  const process = [...host.querySelectorAll('button')].find(button => button.textContent.toLowerCase().includes('view details'));
  await act(async () => process.click());
  expect(document.querySelector('[role="dialog"]').textContent).not.toContain(uid);
});
test('prescription preview does not render old raw or RX-prefixed identifiers', async () => {
  await render(PrescriptionNotePad, { patientName: 'Synthetic Patient', patientId: uid, rxId: `RX-${uid}`, patientMrn: 'MRN-0042' });
  expect(host.textContent).toContain('MRN-0042'); expect(host.textContent).not.toContain(uid);
});

test('signed preview identifies the signature saved with the prescription', async () => {
  const signatureUrl = 'data:image/png;base64,AAAA';
  await render(PrescriptionNotePad, historicalPrescriptionProps({prescriptionSnapshot:{doctor:{signatureUrl}}}));
  expect(host.querySelector('img[alt="Doctor signature"]').getAttribute('src')).toBe(signatureUrl);
  expect(host.textContent).toContain('Signature saved when this prescription was signed.');
});

test('updated signature displays in the preview and the original PDF link is retained', async () => {
  const signatureUrl = 'data:image/png;base64,AAAA';
  const previewSignatureUrl = 'data:image/png;base64,BBBB';
  const order = {pdfUrl:'/api/v1/upload/original.pdf',previewSignatureUrl,prescriptionSnapshot:{doctor:{signatureUrl}}};
  await render(PrescriptionNotePad, {...historicalPrescriptionProps(order),pdfUrl:order.pdfUrl});
  expect(host.querySelector('img[alt="Doctor signature"]').getAttribute('src')).toBe(previewSignatureUrl);
  expect(host.textContent).toContain('Current profile signature shown in preview');
  expect(order.prescriptionSnapshot.doctor.signatureUrl).toBe(signatureUrl);
  expect(host.textContent).toContain('Download Rx PDF');
});
test('audit summaries resolve names and exclude arbitrary nested identifiers without altering source records', () => {
  const row = { actorId: uid, resource: `patients/${uid}`, details: { patientId: uid, nested: { actorId: uid }, revision: 2 } };
  expect(auditPresentation(row, [{ id: uid, name: 'Synthetic Clinician' }])).toEqual({ actor: 'Synthetic Clinician', resource: 'Patient record', details: 'Revision: 2' });
  expect(auditPresentation({ ...row, details: `Opened ${uid}` }).details).toBe('Activity recorded');
  expect(row.details.patientId).toBe(uid);
});
test('audit screen, tooltips and CSV export all omit internal keys', async () => {
  await render(AuditLogs);
  expect(host.textContent).toContain('Synthetic Clinician'); expect(host.textContent).not.toContain(uid);
  expect([...host.querySelectorAll('[title]')].map(node => node.title).join(' ')).not.toContain(uid);
  let exported;
  const originalBlob = globalThis.Blob;
  globalThis.Blob = class extends originalBlob { constructor(parts, options) { super(parts, options); exported = parts.join(''); } };
  const originalCreate = URL.createObjectURL;
  URL.createObjectURL = () => 'blob:synthetic-export';
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  try {
    await act(async () => [...host.querySelectorAll('button')].find(button => button.textContent.includes('Export CSV')).click());
    expect(exported).toContain('Synthetic Clinician'); expect(exported).not.toContain(uid);
    expect(exported).not.toContain('Actor ID');
    expect(mocks.exportLogs).toHaveBeenCalledWith(['log-key']);
  } finally { globalThis.Blob = originalBlob; URL.createObjectURL = originalCreate; }
});

test('historical prescriptions use recorded age, issuer credentials and letterhead without viewer fallbacks', async()=>{
 const order={id:'rx',type:'Prescription',consultationId:'visit',medications:[{name:'Synthetic medicine'}],prescriptionSnapshot:{doctor:{name:'Original signer',specialty:'Recorded specialty',prcNumber:'PRC-123',ptrNumber:'PTR-456',license:'LIC-789'},patient:{name:'Recorded Patient',age:21,gender:'female'},clinic:{name:'Recorded Clinic',address:'Recorded Address',contact:'Recorded Contact'}}};
 await render(ConsultationCard,{consultation:{id:'visit',date:'2020-10-01',status:'Finalized',patient:{name:'Current name',dob:'1980-01-01'}},orders:[order],ordersAreScoped:true});
 // The card lists medicines; the letterhead, signer and age live in the server-built PDF.
 expect(host.textContent).toContain('Synthetic medicine');expect(host.textContent).toContain('PDF is being prepared');expect(host.textContent).not.toContain('123 Medical Center');
 expect(host.querySelector('img[alt="Doctor signature"]')).toBeNull();
 const missing=historicalPrescriptionProps({doctorName:'Original signer'}, {patient:{dob:'1980-01-01'},encounterAge:18});
 expect(missing.patientAge).toBe('18 years');expect(missing.signatureUrl).toBeNull();expect(missing.specialty).toBe('Not recorded');
 expect(historicalPrescriptionProps({},{}).patientAge).toBe('Age not recorded at visit');
});
