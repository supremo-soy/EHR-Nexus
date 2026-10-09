import { readFile } from 'node:fs/promises';
import { after, before, test } from 'node:test';
import { initializeTestEnvironment, assertFails, assertSucceeds } from '@firebase/rules-unit-testing';
import { collection, doc, getDoc, getDocs, query, setDoc, updateDoc, deleteDoc, where, setLogLevel } from 'firebase/firestore';

let env;
before(async () => {
  setLogLevel('silent'); // Expected permission denials are verified by assertions.
  env = await initializeTestEnvironment({
    projectId: 'demo-ehr-nexus',
    firestore: { host: '127.0.0.1', port: 8089, rules: await readFile(new URL('../firestore.rules', import.meta.url), 'utf8') },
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
  });
});
after(async () => { await env?.cleanup(); });
const dbFor = (uid, claims = {}) => env.authenticatedContext(uid, claims).firestore();

test('anonymous reads are denied', async () => {
  await assertFails(getDocs(collection(env.unauthenticatedContext().firestore(), 'appointments')));
});
test('private profiles allow only own get and never collection listing', async () => {
  const db = dbFor('patient-a');
  await assertSucceeds(getDoc(doc(db, 'users', 'patient-a')));
  await assertFails(getDoc(doc(db, 'users', 'patient-b')));
  await assertFails(getDoc(doc(db, 'users', 'doctor')));
  await assertFails(getDocs(collection(db, 'users')));
  await assertFails(getDocs(collection(dbFor('admin'), 'users')));
});
test('protected roles cannot be self-edited', async () => {
  await assertFails(updateDoc(doc(dbFor('patient-a'), 'users', 'patient-a'), { role: 'Administrator' }));
});
test('patient appointment reads require an ownership-filtered query', async () => {
  const db = dbFor('patient-a');
  await assertSucceeds(getDoc(doc(db, 'appointments', 'a')));
  await assertFails(getDoc(doc(db, 'appointments', 'b')));
  await assertSucceeds(getDocs(query(collection(db, 'appointments'), where('patientId', '==', 'patient-a'))));
  await assertFails(getDocs(collection(db, 'appointments')));
});
test('protected patient links and uid mappings work, while matching email grants nothing', async () => {
  const db = dbFor('patient-a', { email: 'shared@example.test' });
  await assertSucceeds(getDoc(doc(db, 'appointments', 'linked')));
  await assertSucceeds(getDoc(doc(db, 'appointments', 'uid-linked')));
  await assertSucceeds(getDocs(query(collection(db, 'appointments'), where('patientId', 'in', ['patient-a', 'record-a', 'record-uid']))));
  await assertFails(getDoc(doc(db, 'appointments', 'email-only')));
});
for (const uid of ['doctor', 'secretary', 'hcw', 'admin']) {
  test(`${uid} can use single-clinic appointment subscriptions`, async () => {
    await assertSucceeds(getDocs(collection(dbFor(uid), 'appointments')));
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
