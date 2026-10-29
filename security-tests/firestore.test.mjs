import { readFile } from 'node:fs/promises';
import { after, before, test } from 'node:test';
import { initializeTestEnvironment, assertFails } from '@firebase/rules-unit-testing';
import { collection, doc, getDoc, getDocs, query, setDoc, updateDoc, deleteDoc, where, setLogLevel } from 'firebase/firestore';

let env;
const emulatorAddress = (process.env.FIRESTORE_EMULATOR_HOST || '127.0.0.1:8089').match(/^(127\.0\.0\.1|localhost):(8089|18089|28089|38089|48089)$/);
if (!emulatorAddress) throw new Error('Rules tests require an allowlisted loopback demo emulator');
before(async () => {
  setLogLevel('silent'); // Expected permission denials are verified by assertions.
  env = await initializeTestEnvironment({
    projectId: 'demo-ehr-nexus',
    firestore: { host: emulatorAddress[1], port: Number(emulatorAddress[2]), rules: await readFile(new URL('../firestore.rules', import.meta.url), 'utf8') },
  });
  await env.withSecurityRulesDisabled(async context => {
    const db = context.firestore();
    for (const [id, role, isActive] of [
      ['patient-a', 'Patient', true], ['patient-b', 'Patient', true],
      ['doctor', 'Doctor', true], ['secretary', 'Secretary', true],
      ['hcw', 'Healthcare Worker', true], ['admin', 'Administrator', true],
      ['disabled', 'Doctor', false], ['demoted', 'Patient', true],
    ]) await setDoc(doc(db, 'users', id), { role, isActive, signatureUrl: 'private' });
    await setDoc(doc(db, 'appointments', 'a'), { patientId: 'patient-a', status: 'pending' });
    await setDoc(doc(db, 'appointments', 'b'), { patientId: 'patient-b', status: 'pending' });
    await updateDoc(doc(db, 'users', 'patient-a'), { patientId: 'record-a' });
    await setDoc(doc(db, 'patients', 'record-uid'), { uid: 'patient-a' });
    await setDoc(doc(db, 'patients', 'record-email'), { email: 'shared@example.test' });
    await setDoc(doc(db, 'appointments', 'linked'), { patientId: 'record-a', status: 'pending' });
    await setDoc(doc(db, 'appointments', 'uid-linked'), { patientId: 'record-uid', status: 'pending' });
    await setDoc(doc(db, 'appointments', 'email-only'), { patientId: 'record-email', status: 'pending' });
    await setDoc(doc(db, 'clinical_drafts', 'private'), { ownerId: 'doctor', formData: { subjective: 'synthetic' } });
    await setDoc(doc(db, 'users', 'pending-secretary'), {role:'Secretary',isActive:true,pendingInvitationId:'synthetic-pending'});
    await setDoc(doc(db, 'secretary_invitations', 'private'), {state:'pending'});
  });
});
after(async () => { await env?.cleanup(); });
const dbFor = (uid, claims = {}) => env.authenticatedContext(uid, claims).firestore();

test('pending invitations cannot gain direct portal access even with active set', async () => {
  const db=dbFor('pending-secretary');
  await assertFails(getDoc(doc(db,'appointments','a')));
  await assertFails(getDoc(doc(db,'users','pending-secretary')));
  await assertFails(updateDoc(doc(db,'users','pending-secretary'),{pendingInvitationId:null}));
});
test('invitation lifecycle records are server-only for every portal role', async () => {
  for (const uid of ['doctor','admin','secretary','patient-a']) {
    const ref=doc(dbFor(uid),'secretary_invitations','private');
    await assertFails(getDoc(ref));await assertFails(updateDoc(ref,{state:'active'}));
  }
});

test('anonymous reads are denied', async () => {
  await assertFails(getDocs(collection(env.unauthenticatedContext().firestore(), 'appointments')));
});
test('private profiles require the session-authorized API', async () => {
  const db = dbFor('patient-a');
  await assertFails(getDoc(doc(db, 'users', 'patient-a')));
  await assertFails(getDoc(doc(db, 'users', 'patient-b')));
  await assertFails(getDoc(doc(db, 'users', 'doctor')));
  await assertFails(getDocs(collection(db, 'users')));
  await assertFails(getDocs(collection(dbFor('admin'), 'users')));
});
test('protected roles cannot be self-edited', async () => {
  await assertFails(updateDoc(doc(dbFor('patient-a'), 'users', 'patient-a'), { role: 'Administrator' }));
});
test('owned appointment documents and filtered queries cannot bypass API sessions', async () => {
  const db = dbFor('patient-a');
  await assertFails(getDoc(doc(db, 'appointments', 'a')));
  await assertFails(getDoc(doc(db, 'appointments', 'b')));
  await assertFails(getDocs(query(collection(db, 'appointments'), where('patientId', '==', 'patient-a'))));
  await assertFails(getDocs(collection(db, 'appointments')));
});
test('protected patient links and matching email cannot bypass API sessions', async () => {
  const db = dbFor('patient-a', { email: 'shared@example.test' });
  await assertFails(getDoc(doc(db, 'appointments', 'linked')));
  await assertFails(getDoc(doc(db, 'appointments', 'uid-linked')));
  await assertFails(getDocs(query(collection(db, 'appointments'), where('patientId', 'in', ['patient-a', 'record-a', 'record-uid']))));
  await assertFails(getDoc(doc(db, 'appointments', 'email-only')));
});
for (const uid of ['doctor', 'secretary', 'admin']) {
  test(`${uid} cannot use legacy direct appointment subscriptions`, async () => {
    await assertFails(getDocs(collection(dbFor(uid), 'appointments')));
  });
}
for (const uid of ['patient-a', 'doctor', 'secretary', 'admin']) {
  test(`${uid} cannot write appointments directly`, async () => {
    const db = dbFor(uid);
    await assertFails(setDoc(doc(db, 'appointments', `new-${uid}`), { patientId: 'patient-a' }));
    await assertFails(updateDoc(doc(db, 'appointments', 'a'), { status: 'approved' }));
    await assertFails(deleteDoc(doc(db, 'appointments', 'a')));
  });
}
test('disabled and demoted accounts cannot preserve old token privileges', async () => {
  await assertFails(getDocs(collection(dbFor('disabled', { role: 'Doctor' }), 'appointments')));
  await assertFails(getDocs(collection(dbFor('demoted', { role: 'Doctor' }), 'appointments')));
  await assertFails(getDocs(collection(dbFor('unprovisioned', { role: 'Administrator' }), 'appointments')));
});
test('drafts and clinical collections are accessible only through the API', async () => {
  for (const uid of ['patient-a', 'doctor', 'admin']) {
    const db = dbFor(uid);
    await assertFails(getDoc(doc(db, 'clinical_drafts', 'private')));
    await assertFails(setDoc(doc(db, 'consultations', 'bypass'), { status: 'Finalized' }));
  }
});

test('job payloads, audit and operational state cannot be read or changed directly', async () => {
  for (const uid of ['patient-a', 'doctor', 'admin']) {
    for (const name of ['tasks', 'task_payloads', 'auditLogs', 'operations', 'worker_heartbeats', 'dashboard_reports']) {
      const reference = doc(dbFor(uid), name, 'synthetic-private');
      await assertFails(getDoc(reference));
      await assertFails(setDoc(reference, { status: 'SUCCESS' }));
    }
  }
});

test('retired health worker accounts cannot read appointments even with legacy role claims', async () => {
  await assertFails(getDocs(collection(dbFor('hcw', {role:'Healthcare Worker'}), 'appointments')));
  await assertFails(getDoc(doc(dbFor('hcw'), 'appointments', 'a')));
});

test('direct client reads stay denied across sign-out and a fresh sign-in',async()=>{
 const uid='signed-out',stamp=1750000000;
 await env.withSecurityRulesDisabled(async context=>{
  await setDoc(doc(context.firestore(),'users',uid),{role:'Doctor',isActive:true,revokedWebAuthTimes:[]});
 });
 const db=dbFor(uid,{auth_time:stamp});await assertFails(getDoc(doc(db,'appointments','a')));
 await env.withSecurityRulesDisabled(async context=>updateDoc(doc(context.firestore(),'users',uid),{revokedWebAuthTimes:[stamp]}));
 await assertFails(getDoc(doc(db,'appointments','a')));await assertFails(getDoc(doc(db,'users',uid)));
 await assertFails(getDoc(doc(dbFor(uid,{auth_time:stamp+1}),'appointments','a')));
});

test('billing, source uploads, feedback, sessions, exports and account recovery deny direct client reads and writes',async()=>{
 for(const uid of ['patient-a','doctor','secretary','admin','hcw','disabled']){
  for(const name of ['appointment_payments','appointment_payment_attempts','appointment_refunds','payment_exceptions','payment_reconciliation_runs','operational_alerts','operational_events','uploaded_files','ai_feedback_logs','accountSessions','account_operations','account_operation_locks','supportIssues','requests','laboratory','medications','orders']){
   const reference=doc(dbFor(uid),name,'guessed-private-id');
   await assertFails(getDoc(reference));await assertFails(setDoc(reference,{ownerId:uid,status:'Released'}));
  }
 }
});
