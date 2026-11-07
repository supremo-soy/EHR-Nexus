import { test } from 'node:test';
import assert from 'node:assert/strict';
import { clearLegacyClinicalDrafts } from '../frontend-web/src/utils/draftPrivacy.js';

test('account transitions remove clinical drafts and preserve preferences', () => {
  const values = new Map([['theme', 'dark'], ['ehr_nexus_draft_patient-a', 'synthetic note'], ['ehr_nexus_draft_patient-b', 'other synthetic note']]);
  const storage = { get length() { return values.size; }, key: i => [...values.keys()][i], removeItem: key => values.delete(key) };
  assert.equal(clearLegacyClinicalDrafts(storage), true);
  assert.deepEqual([...values], [['theme', 'dark']]);
});
test('storage failures cannot block logout', () => {
  assert.equal(clearLegacyClinicalDrafts({ get length() { throw new Error('storage blocked'); } }), false);
});
