import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import { completionPatientUpdate, proposedMedications } from '../frontend-web/src/utils/clinicalCommands.js';
import { updateWorkspaceDraft } from '../frontend-web/src/utils/workspaceFlow.js';
const fixture = JSON.parse(readFileSync('fixtures/android-workspace-contract.json', 'utf8'));
test('web completion mapping matches the fixture used by native and real backend contracts', () => {
  expect(completionPatientUpdate({}, fixture.draft)).toEqual(fixture.patientUpdate);
  expect(proposedMedications(fixture.draft.ordersMeds)).toEqual(fixture.medications);
});
test('native-shaped draft remains editable on web without losing future facts, false or explicit unknown', () => {
  const draft = { ...structuredClone(fixture.draft), futureClinicalFact: { confirmed: false, value: null } };
  const next = updateWorkspaceDraft(draft, previous => ({ ...previous, plan: 'Synthetic revised plan' }));
  expect(next.futureClinicalFact).toEqual(draft.futureClinicalFact);
  expect(completionPatientUpdate({}, next)).toEqual(fixture.patientUpdate);
  expect(next.ordersMeds).toEqual(draft.ordersMeds);
});
